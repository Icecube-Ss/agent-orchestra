<p align="center"><a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.ja.md">日本語</a> · <strong>한국어</strong> · <a href="README.fr.md">Français</a></p>

<h1 align="center"><img src="docs/intro-ko.svg" alt="Agent Orchestra V0.4.1 · 카드 한 장으로 총괄, 실행, 독립 검토를 맡길 AI를 정합니다." width="100%"></h1>

**Agent Orchestra**는 여러 AI의 역할을 내 컴퓨터에서 관리하는 도구입니다. 자주 쓰는 역할 분담을 카드로 저장해 두고 작업을 시작할 때 선택합니다. 오탈자는 Codex에 맡기고, 코드 변경은 Codex가 총괄하고 실행한 뒤 ZCode가 독립적으로 검토하도록 구성할 수 있습니다.

[설치 안내](docs/install.md) · [클라이언트 연동](docs/hosts.md) · [화면 예시](docs/gallery.md) · [지원 클라이언트](#지원-클라이언트) · [테스트 기록](docs/verification.md) · [기여 방법](CONTRIBUTING.md) · [라이선스](#상업적-이용과-라이선스)

> [!TIP]
> **설정 열기** — 클라이언트 연동을 설치한 뒤 로컬 명령을 실행할 수 있는 대화에서 아래 영어 명령만 그대로 보내세요.
>
> ```text
> Open collaboration card settings
> ```
>
> Codex에서는 내장 브라우저로 열 수 있습니다. 다른 클라이언트는 [연동 안내](docs/hosts.md)를 참고하세요. 새 터미널에서 `agent-orchestra settings`를 실행해도 됩니다.
>
> 설정을 열면 로컬 서비스가 자동으로 시작됩니다. 페이지가 연결되어 있는 동안 계속 사용할 수 있으며 마지막 페이지를 닫으면 약 2분 후에 종료됩니다. 다시 열 때도 위 방법을 사용하세요.

**V0.4.1 체험판** · [세 운영체제의 자동 테스트](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml?query=branch%3Amain) · [카드가 자동으로 뜨는 클라이언트](#지원-클라이언트)

설정 화면은 중국어와 영어를 지원합니다. 상세 안내와 화면 예시는 중국어로 제공됩니다.

## 카드를 사용하는 이유

평소 Codex에서 코드를 작성하고 Antigravity나 ZCode도 구독하고 있다면 자주 쓰는 조합을 카드로 저장해 두세요. 작업에 따라 실행과 검토를 맡을 AI를 고를 수 있습니다.

- **공식 클라이언트의 로그인 세션을 사용합니다.** Codex는 ChatGPT, Antigravity는 `agy`, Claude Code는 Claude.ai, ZCode는 로그인한 클라이언트를 이용합니다. 인증 정보는 공식 클라이언트나 운영체제의 자격 증명 저장소에서 관리하고 프로젝트에는 참조 정보만 저장합니다.
- **호출 경로를 직접 정합니다.** 구독으로 호출할 때 연결 주소와 인증 정보를 바꿀 수 있는 환경 변수를 제외합니다. Codex에는 `--ignore-user-config`도 적용합니다. 한 서비스에서는 구독과 API 키 중 하나만 활성화할 수 있습니다. 구독 호출이 실패해도 유료 키로 전환하지 않습니다. Antigravity는 한도 초과가 명확히 확인된 경우에만 다른 한도를 쓰는 예비 모델로 한 번 재시도할 수 있습니다.
- **검토는 독립적으로 진행합니다.** 총괄 담당이 방향을 정하고 실행 담당이 결과물을 만듭니다. 각 검토자는 다른 검토자의 의견을 보지 않고 같은 버전을 확인합니다. 총괄이나 실행을 맡은 AI는 검토를 겸할 수 없습니다.

설정에서 [공식 API 또는 사용자 지정 서비스](docs/install.md#管理外部服务)를 추가할 수 있습니다. 새로운 구독형 클라이언트를 연동하려면 로컬 어댑터가 필요합니다. [기여 안내](CONTRIBUTING.md)를 참고하세요. 모든 실제 계정과 요금제를 시험한 것은 아닙니다. [테스트 범위](docs/verification.md)

### 외부 서비스 3곳 연동 결과

로컬 기록에서 Antigravity 호출 2건과 ZCode 호출 1건이 성공한 것을 확인했습니다. Alibaba Cloud Bailian은 연결 테스트만 진행했습니다. **한도는 각 제공자 화면에서 직접 확인했습니다. Agent Orchestra는 요금제 잔여 한도를 조회하지 않습니다.** 계정과 시간 정보는 제외했습니다.

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="docs/service-check-ko-mobile.png">
    <img src="docs/service-check-ko.png" width="100%" alt="Antigravity 2회, ZCode 1회 호출이 성공했습니다. Bailian은 연결 테스트만 통과했습니다. 한도는 직접 확인했습니다.">
  </picture>
</p>

## 빠른 시작

**Python 3.10 이상**과 pip를 준비하고 [main 브랜치 ZIP](https://github.com/Icecube-Ss/agent-orchestra/archive/refs/heads/main.zip)을 내려받아 압축을 모두 풉니다. 설치 전에 [설치 스크립트](install.py)와 [추가될 대화 지침](runtime/instructions.md)을 확인하세요.

| 운영체제 | 설치 방법 | API 키 저장소 |
| --- | --- | --- |
| Windows | [install.cmd](install.cmd)를 두 번 클릭합니다. 바탕 화면 바로 가기는 선택 사항입니다. 마지막 질문에 `y`를 입력하면 바로 설정이 열립니다. | Windows 자격 증명 관리자 |
| macOS | [가상 환경을 만들고](docs/install.md#macos-与-linux-安装) `keyring`을 설치한 뒤 `install.py`를 실행합니다. | 키체인 |
| Linux | [같은 명령](docs/install.md#macos-与-linux-安装)을 사용합니다. 키를 저장하려면 데스크톱 키링의 잠금을 해제합니다. | Secret Service |

표는 기본 Codex 연동 기준입니다. 다른 클라이언트에는 `python -X utf8 install.py --host zcode`와 같은 [전용 설치 명령](docs/hosts.md#从哪里开始)을 사용합니다. 기존 Codex 대화 지침은 유지됩니다.

기본 설치는 사용자 계정의 `~/.codex/AGENTS.md`를 백업하고 업데이트합니다. 처음부터 터미널 또는 MCP만 쓰려면 `--standalone` 옵션으로 이 파일의 변경을 건너뛸 수 있습니다. 설치 과정에서 자동으로 로그인하거나 외부 서비스를 활성화하지 않습니다.

**먼저 체험하려면** [V0.4 오프라인 데모](docs/OrchestraLab-20261222-Codex-V0.4.html)를 내려받아 브라우저로 여세요. 키 없이 카드 선택, 서비스 이용 불가, 시간 초과를 재현할 수 있습니다. 작업을 전송하거나 로컬 설정을 바꾸지 않습니다.

## 첫 협업 카드 만들기

1. 서비스 연결 설정에서 ZCode를 선택하고 클라이언트에 로그인합니다. 로컬 확인을 통과하면 서비스를 활성화합니다. [다른 공식 서비스나 사용자 지정 API](docs/install.md#管理外部服务)를 추가해도 됩니다.
2. 카드 목록에서 항목을 추가합니다. 총괄과 실행은 Codex, 독립 검토는 ZCode로 지정하고 카드 이름을 정합니다. 호출 미리보기에서 모델을, 선택지 미리보기에서 표시 순서를 확인한 뒤 상단의 **Save all**을 누릅니다.
3. 카드가 허용된 Codex 대화에서 새 작업을 보내고 저장한 카드를 선택합니다. **사용 가능한 항목이 하나뿐이면 선택 화면이 뜨지 않습니다.**

[![Codex가 현재 대화에서 작업하고 ZCode가 기본 모델로 검토하는 예시입니다. 미리보기에서는 요청을 보내지 않습니다.](docs/posters/01-cover.png)](docs/gallery.md)

카드만 저장하려면 **Save options**를 누르세요. 표시 범위에 대한 변경은 초안으로 남습니다. 항목 오른쪽의 체크박스를 선택해 [여러 항목을 한꺼번에 삭제](docs/gallery.md#批量删除选项)할 수 있습니다. 확정하기 전에 이름을 확인할 수 있으며 첫 항목은 항상 유지됩니다. 목록 위에 전체 개수와 [남은 저장 용량](docs/install.md#预览与保存)이 표시됩니다.

설정 전에는 [서비스 목록](docs/service-sign-in.png)에 ‘미설정’만 표시됩니다. 설정 후에는 로그인 방식 옆에 ‘비활성화’ 또는 ‘활성화’가 표시됩니다. OpenAI 상세 화면에서는 현재 세션과 별도 호출을 구분합니다. 중국 본토용 BigModel과 해외용 Z.AI는 ZCode 항목에서 설정합니다. **Restore defaults**는 기존 설정과 카드를 유지하면서 목록에서 제거한 기본 서비스를 복원합니다.

구독과 API 키 사이를 전환하려면 해당 탭에서 **Switch to…** 버튼을 누르고 저장하세요. 역할은 유지됩니다. **서비스 자체를 비활성화하면 연결된 카드가 삭제됩니다.** 조합을 잠시 숨기려면 해당 항목만 비활성화하세요.

[선택지 미리보기](docs/option-preview.png) · [저장 범위](docs/install.md#预览与保存) · [키와 저장 위치](docs/install.md#密钥与存储位置) · [표시 시점과 범위](docs/gallery.md#时机与范围) · [전체 설정 화면](docs/orchestra-settings.png)

## 예비 모델 설정

1. 서비스 설정에서 **Antigravity**를 선택합니다. 서로 다른 한도를 쓰는 [기본 모델과 예비 모델](docs/gallery.md#模型与额度)을 선택하고 **Save all** 또는 **Save Antigravity settings**를 누릅니다. **Saved** 행에서 기본 모델을 확인하세요.
2. 카드의 독립 검토자로 Antigravity를 지정하고 검토 모델 정책을 자동 전환으로 설정합니다.

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="docs/model-fallback-mobile.png">
    <img src="docs/model-fallback.png" width="100%" alt="Antigravity의 기본 모델 한도 소진을 재현하면 검토 모델이 Claude Opus 5.5에서 Gemini Carbon으로 바뀝니다. 재시도는 한 번입니다.">
  </picture>
</p>

[호출 미리보기](docs/gallery.md#预演额度不足)에서 기본 모델의 한도 소진을 시뮬레이션하면 검토 모델이 **Claude Opus 5.5**에서 **Gemini Carbon**으로 바뀝니다. 요청은 전송되지 않습니다. 확인한 뒤 **Save options**를 누르세요.

Antigravity는 명시적인 한도 초과 응답을 받았을 때만 예비 모델로 **한 번** 재시도합니다. 다음 작업은 다시 기본 모델부터 시작합니다.

Bailian과 Ark는 역할별로 기본 모델 또는 예비 모델을 고정할 수 있습니다. 자동 생성된 카드 이름은 모델에 따라 달라집니다. 선택지 미리보기 아래에는 서비스 이름만 표시하고, 호출 미리보기에는 모델명과 추론 강도를 별도로 표시합니다. [전환 전후 이름 비교](docs/gallery.md#按模型策略显示名称)

### 작업에 따라 실행 모델 선택하기

Bailian, Ark 또는 Antigravity에서 기본 모델과 예비 모델을 설정하고 **Task-based selection**을 켠 뒤 저장하세요. Codex가 주도하고 Ark가 실행하면 카드에는 ‘Ark’만 표시됩니다. 주도 모델이 작업 유형을 판단하면 로컬 점수를 기준으로 전송 전에 실행 모델 하나를 선택합니다. 비교할 점수가 부족하면 사용자가 이번 작업에 쓸 모델을 지정합니다.

[미리 보기](docs/task-fit.png) · [점수 및 실행 규칙(중국어)](docs/install.md#智能调用)

## 지원 클라이언트

**호스트**는 작업을 입력하는 클라이언트입니다. 카드와 설정은 공유하지만 질문을 표시하는 방식은 클라이언트마다 다릅니다. ZCode에 검토를 맡기는 것과 ZCode에서 작업을 시작하는 것은 별개의 작업입니다. [연동 설치, 비활성화 및 제거](docs/hosts.md)

| 호스트 | 카드 선택 방식 | 확인한 내용 |
| --- | --- | --- |
| Codex | 대화 지침으로 선택 창 요청 | 첫 메시지, 후속 요청, 대기열, 작업 중 개입, 적용 범위 |
| Antigravity | 플러그인이 대화에서 질문하거나 웹에서 먼저 선택 | 호스트 이름, 모의 제출, SDK 선택 및 취소, 설정 명령 |
| ZCode | 제출 훅 또는 웹에서 먼저 선택 | 훅 실행, 같은 이름의 외부 CLI 구분 |
| WorkBuddy | 훅 또는 플러그인 | 명령, 설정 병합, 플러그인 매니페스트 |
| Qoder | 제출 시 질문 또는 웹에서 먼저 선택 | 두 종류의 설정 디렉터리, 실행 및 제거 |
| TRAE | 전역 훅 또는 웹에서 먼저 선택 | 두 설정 디렉터리, 재설치, 기존 설정 유지 |
| DSH | 플러그인이 턴 시작 시 질문 | 공식 질문 서비스, 웹 설정 플러그인 설치와 제거 |
| Qwen Go（千问 Go） | 스킬에서 수동 선택, 기업용은 훅 지원 | 스킬 패키지, 로컬 HTTP 인증, 이벤트 처리 |
| Doubao（豆包） | 로컬 도구가 없을 때 터미널에서 선택 | 수동 진입만 확인. 일반 대화의 자동 표시는 미검증 |
| Doubao Office（豆包办公） | 로컬 권한이 있으면 스킬로 직접 선택 | 스킬과 플러그인 패키지 구성, 로컬 설정 화면 |

**모델이 작업을 받기 전에 카드를 선택하려면** Antigravity 설치 시 `--antigravity web`을 사용합니다. ZCode, WorkBuddy, Qoder, TRAE의 사용자 훅에는 `--picker web`을 추가할 수 있습니다. 클라이언트가 훅의 완료를 기다려야 합니다. 대화에서 질문이 나타나는 순서는 클라이언트가 정합니다. 사용할 수 있는 항목이 하나면 질문을 생략합니다.

**Codex 장기 작업**에서는 기본적으로 사용자 요청 하나에 최대 한 번만 질문합니다. 도구 실행이나 컨텍스트 압축은 다시 질문을 띄우지 않습니다. 새 요청은 [시점과 범위](docs/install.md#第一次打开)를 다시 확인합니다.

**공통 진입점**으로 터미널에서 `agent-orchestra choose` 또는 `agent-orchestra web`을 실행해 수동으로 선택할 수 있습니다. `agent-orchestra run`은 단계마다 확인합니다. 다른 클라이언트는 [MCP 메뉴와 확인 양식](docs/install.md#终端网页和其他宿主)을 사용할 수 있습니다.

### 테스트 현황

[main 자동화 테스트](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml?query=branch%3Amain)는 Windows, macOS 15 Intel, Ubuntu와 Python 3.10, 3.13을 조합한 6개 작업으로 구성됩니다. 각 작업에서 설치와 재설치, 단위 테스트 74개, 오프라인 패키징을 확인합니다. 위 10개 클라이언트의 MCP 진입점 12개에 모의 검토 요청을 사용합니다. Python 3.13에서는 Antigravity SDK와 DSH 질문 API를 추가로 테스트하고, Ubuntu 3.13에서는 브라우저 상호작용과 DSH 플러그인 패키지도 확인합니다.

테스트에는 생성한 메시지와 로컬 모의 서비스를 사용합니다. **각 데스크톱 클라이언트에서 실제 계정에 로그인하거나 요금이 발생하는 호출을 수행하지 않았습니다.** 화면 없이 실행한 Antigravity SDK는 외부 전송 확인 단계에서 취소해 모의 검토자가 받은 요청은 0건이었습니다. 별도의 테스트 클라이언트가 명시적으로 승인했을 때는 1건이 전송됐습니다. [근거 및 재현 방법](docs/verification.md)

## 외부 서비스 사용량

오른쪽 위의 사용량 화면은 **외부 서비스 호출만** 집계합니다. 연간 히트맵 아래에는 로컬 시간 기준 오늘 날짜와 사용량이 기본으로 표시됩니다. 포인터를 올려 다른 날짜를 확인하고, 영역을 벗어나면 오늘로 돌아옵니다. **Today**를 선택하면 오늘의 호출 횟수와 모델별 비중이 표시됩니다. 최근 7일 또는 30일을 선택하면 해당 기간의 사용량 추세와 모델별 비중이 표시됩니다. 기간을 변경해도 연간 합계는 그대로 유지됩니다.

영역 차트의 세로축은 외부 서비스가 보고한 일별 토큰 합계를 나타냅니다. 곡선은 각 날짜의 실제 값을 지납니다. 포인터를 올리거나 화면을 탭하거나 좌우 방향키를 눌러 날짜별 수치를 확인하세요. 주황색 점선은 호출 기록은 있지만 사용량이 보고되지 않은 날을 표시합니다. 그림은 예시 데이터입니다.

<picture>
  <source media="(max-width: 600px)" srcset="docs/analytics-en-mobile.png">
  <img src="docs/analytics-en.png" width="100%" alt="연간 히트맵, 최근 30일의 추세와 모델별 비율. 토큰 사용량이 보고된 호출과 보고되지 않은 호출을 나눠 집계합니다.">
</picture>

[최근 7일과 일별 내역](docs/orchestra-usage-en.png) · [최근 30일](docs/analytics-en.png) · [모바일 화면](docs/orchestra-usage-en-mobile.png)

**언제 갱신되나요?** 요청은 발송 후 진행 중으로 표시되고 완료되면 합계에 들어갑니다. 화면이 보이는 동안 기본적으로 10초마다 확인하며 직접 새로 고칠 수도 있습니다. 일별 상세 내역에서 `Ark / deepseek-v4-1-flash-261214`처럼 서비스 제공자와 모델을 구분해 볼 수 있습니다.

**왜 기록이 없나요?** 처음 설치했거나 현재 호스트만 사용한 경우에는 기록이 없을 수 있습니다. 토큰 수가 반환되지 않아도 호출은 집계하며 미보고 항목으로 구분합니다. 과거 대화나 서비스 청구서를 자동으로 가져오지 않습니다. 호스트 사용량, 잔여 한도, 청구 내역은 각 제공자에게 확인하세요. [집계 범위와 정리 방법](docs/install.md#本机统计)

## 개인정보 보호와 도움말

- 외부 서비스에는 해당 단계에 필요한 내용이 전송됩니다. 작업과 연결 테스트에는 요금이 발생할 수 있습니다. 호출이 실패해도 다른 과금 경로로 자동 전환하지 않습니다.
- 구독 로그인은 각 제공자의 클라이언트에서 관리합니다. 로컬 설정 링크, 키, 원본 구성 파일, 사용량 데이터베이스를 공유하지 마세요. [데이터와 권한](docs/install.md#数据与权限)
- [첫 실행 문제 해결](docs/install.md#第一次打开) · [이전 및 롤백](docs/install.md#迁移与回滚) · [비활성화 및 제거](docs/install.md#停用与卸载) · [크로스 플랫폼 설계](docs/portable-design.md)
- [Icecube-Ss](https://github.com/Icecube-Ss)가 관리합니다. 일반 문의는 [Issue](https://github.com/Icecube-Ss/agent-orchestra/issues)로, 코드나 문서 변경은 [기여 가이드](CONTRIBUTING.md)에 따라 풀 리퀘스트로 보내세요. 민감한 문제는 [비공개로 신고](SECURITY.md)해 주세요.

## 상업적 이용과 라이선스

소스 코드는 [Agent Orchestra 비상업적 사용 라이선스 1.0](LICENSE)에 따라 공개합니다. 약관에 따라 개인 학습, 비상업적 교육, 연구 및 커뮤니티 교류에 사용할 수 있습니다. 배포 시 저작권 고지와 라이선스 전문을 유지하고 변경 사항을 명시해야 합니다.

**상업적 이용에는 사전에 저자의 서면 허가가 필요합니다.** 기업 내부 업무, 상용 제품 통합, 유료 서비스, 고객 납품 등에 사용하려면 사용 주체, 버전, 용도와 범위를 적어 [johnicessss@gmail.com](mailto:johnicessss@gmail.com) 으로 문의해 주세요.
