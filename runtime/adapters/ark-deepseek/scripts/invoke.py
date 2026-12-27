"""Ask the configured Volcengine Ark endpoint using the existing CLI profile."""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'card-editor'))

def ask_model(model, task, preview, effort=""):
    import http.client, vault as win32cred
    try:
        key = win32cred.CredRead("AgentOrchestra/Ark-DeepSeek/API", 1)["CredentialBlob"].decode("utf-16le")
    except Exception:
        sys.exit("无法读取 Ark 的 系统凭据")
    if not key or not key.isascii() or not key.isprintable():
        sys.exit("Ark 凭据格式错误")
    payload = {"model": model, "messages": [{"role":"user","content":task}]}
    if effort:
        if effort not in ("none","low","medium","high","xhigh","max"):
            sys.exit("无效的 Ark 思考强度，请重新保存接入设置")
        payload["reasoning_effort"] = effort
    body = json.dumps(payload,ensure_ascii=False).encode()
    if preview:
        print(json.dumps({"dry_run":True,"model":model,"credential_loaded":True,"reasoning_effort":effort or "auto"}))
        return
    conn = http.client.HTTPSConnection("ark.cn-beijing.volces.com", timeout=600)
    import usage
    try:
        with usage.Attempt("Ark DeepSeek",model,600) as meter:
            conn.request("POST", "/api/v3/chat/completions", body, {"Authorization":"Bearer "+key,"Content-Type":"application/json"})
            r = conn.getresponse()
            if r.status != 200:
                sys.exit(f"Ark HTTP {r.status}，请检查模型权限与凭据")
            meter.payload = result = json.load(r)
            reply = result["choices"][0]["message"]["content"]
            if not isinstance(reply,str) or not reply.strip():
                sys.exit("Ark 未返回正文")
            print(json.dumps({"model":result.get("model",model),"response":reply}, ensure_ascii=False))
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError):
        sys.exit("Ark 网络或响应异常，未自动重试")
    finally:
        conn.close()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--model")
    group.add_argument("--card-policy",choices=('main','alt'))
    args = parser.parse_args()
    config = Path(__file__).resolve().parents[1] / "model.txt"
    profile = Path(__file__).resolve().parents[3]/'card-editor/models.json'
    saved = json.loads(profile.read_text(encoding='utf8')) if profile.exists() else {}
    if saved and saved.get('url')!='https://ark.cn-beijing.volces.com/api/v3/chat/completions':
        sys.exit('不支持的 Ark 接口地址')
    if args.card_policy=='alt':
        if not saved.get('arkBackup'):parser.error('No backup configured')
        saved=dict(saved,model=saved['arkBackup'],arkEffort=saved.get('arkBackupEffort',''))
    model = args.model or saved.get('model') or (config.read_text(encoding="utf-8-sig").strip() if config.exists() else "")
    if not re.fullmatch(r"[a-zA-Z0-9][A-Za-z0-9._:-]+", model):
        parser.error("请先设置方舟 DeepSeek 的接入点 ID 或模型 ID")
    from task_input import read_task
    task = read_task()
    if not task:
        parser.error("缺少任务")
    effort = saved.get('arkEffort','') if saved.get('model')==model else ''
    if os.environ.get("AO_EXECUTION_PIN"):
        import task_fit
        task_fit.verify("Ark DeepSeek", args.card_policy, model, effort, enabled=saved.get("taskFit"))
    if os.name!='nt' or not model.startswith('ep-') or saved.get('model')==model:
        return ask_model(model, task, args.dry_run, effort)
    runner = Path(os.environ["APPDATA"]) / "npm/node_modules/@volcengine/ark-cli/scripts/run.js"
    node = shutil.which("node")
    if not runner.is_file() or not node:
        parser.error("Ark CLI 或 Node.js 未找到")
    cmd = [node, str(runner), "+chat", "--profile", "platform_cn-beijing_accountwide",
           "--model", model, "--format", "json", "--no-progress"]
    if args.dry_run:
        cmd.append("--dry-run")
    cmd.append("仅依据以下文本回答，不执行外部操作。\n" + task)
    if len(subprocess.list2cmdline(cmd).encode("utf-16-le")) >= 60000:
        parser.error("输入过长，请缩短或分段")
    run_cli(cmd, model, args.dry_run)


def run_cli(cmd, model, preview):
    from contextlib import nullcontext
    import usage
    with nullcontext() if preview else usage.Attempt("Ark DeepSeek",model,600) as meter:
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=600, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if p.returncode:
            sys.exit(f"Ark CLI 调用失败，退出码 {p.returncode}，请核对授权、模型及协议")
        data = json.loads(p.stdout)
        if data.get("ok") is False:
            sys.exit("Ark CLI 拒绝请求")
        if preview:
            print(json.dumps({"dry_run": True, "model": model}))
            return
        result = data.get("data") or data
        meter.payload = result if "usage" in result else data
        reply = result.get("content")
        if not isinstance(reply, str) or not reply.strip():
            sys.exit("未收到正式回答，请检查响应结构，不要自动重试")
        print(json.dumps({"model": model, "response": reply}, ensure_ascii=False))


if __name__ == "__main__":
    main()
