<p align="center"><a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <strong>Français</strong></p>

<h1 align="center"><img src="docs/intro-fr.svg" alt="Agent Orchestra V0.4.1 · Une carte pour répartir le pilotage, l’exécution et la relecture indépendante." width="100%"></h1>

**Agent Orchestra** est un outil local pour répartir le travail entre plusieurs assistants IA. Enregistrez les rôles sur une carte et choisissez-la au début de chaque tâche. Pour une coquille, Codex suffit. Pour modifier du code, Codex peut piloter et réaliser la tâche, puis ZCode relire le résultat de façon indépendante.

[Installation](docs/install.md) · [Configuration des clients](docs/hosts.md) · [Galerie](docs/gallery.md) · [Clients compatibles](#clients-compatibles) · [Tests](docs/verification.md) · [Contribuer](CONTRIBUTING.md) · [Licence](#usage-commercial-et-licence)

> [!TIP]
> **Ouvrir les réglages** — Après avoir installé l’intégration de votre client, envoyez cette commande en anglais, sans autre texte, dans une conversation qui accepte les commandes locales.
>
> ```text
> Open collaboration card settings
> ```
>
> Codex peut ouvrir la page dans son navigateur intégré. Pour les autres clients, consultez le [guide de configuration](docs/hosts.md). Vous pouvez aussi exécuter `agent-orchestra settings` dans un nouveau terminal.
>
> Le service local démarre à l’ouverture des paramètres. Il reste actif tant qu’une page est connectée et s’arrête environ deux minutes après la fermeture de la dernière page. Pour le relancer, utilisez l’une des méthodes ci-dessus.

**Version d’essai V0.4.1** · [Tests sur trois systèmes](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml?query=branch%3Amain) · [Quels clients affichent le sélecteur ?](#clients-compatibles)

L’éditeur est disponible en chinois et en anglais. Les guides détaillés et les captures d’écran sont en chinois.

## Pourquoi des cartes ?

Si vous programmez dans Codex et disposez aussi d’un abonnement à Antigravity ou à ZCode, vous pouvez enregistrer vos répartitions habituelles. À chaque demande, choisissez qui exécute la tâche et qui relit le résultat.

- **Connexion par les clients officiels.** Codex utilise votre session ChatGPT, Antigravity passe par `agy`, Claude Code utilise Claude.ai et ZCode s’appuie sur son client déjà connecté. Le client officiel ou le trousseau du système conserve les identifiants. Le projet enregistre uniquement des références.
- **Maîtrise du mode d’accès.** Pour les appels par abonnement, l’outil écarte les variables d’environnement susceptibles de remplacer l’adresse ou les identifiants. Codex utilise aussi `--ignore-user-config`. Chaque service passe soit par l’abonnement, soit par une clé API. Un échec de l’abonnement ne déclenche jamais un appel payant via une clé. Si le fournisseur signale explicitement un quota épuisé, Antigravity peut réessayer une fois avec un modèle configuré sur un autre quota.
- **Relecture indépendante.** Le responsable définit la marche à suivre, l’exécutant produit le résultat et chaque relecteur examine la même version sans voir les commentaires des autres. Les deux premiers rôles ne peuvent pas relire leur propre travail.

Vous pouvez ajouter des [API officielles ou des services personnalisés](docs/install.md#管理外部服务) dans les réglages. Pour un nouveau client par abonnement, il faut un adaptateur local. Consultez le [guide de contribution](CONTRIBUTING.md). Tous les comptes et forfaits réels n’ont pas été vérifiés. [Périmètre des tests](docs/verification.md)

### Essai de trois services externes

Le journal local indique deux appels réussis à Antigravity et un à ZCode. Pour Alibaba Cloud Bailian, seul le test de connexion a été vérifié. **J’ai relevé les quotas manuellement sur les pages des fournisseurs. Agent Orchestra ne consulte pas le solde des forfaits.** Les identifiants et les indications de date et d’heure ont été retirés.

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="docs/service-check-fr-mobile.png">
    <img src="docs/service-check-fr.png" width="100%" alt="Le journal indique 2 appels réussis à Antigravity, 1 à ZCode et un test de connexion réussi à Bailian. Les quotas ont été relevés à la main.">
  </picture>
</p>

## Démarrage rapide

Installez **Python 3.10 ou une version ultérieure** et pip. Téléchargez [l’archive ZIP de main](https://github.com/Icecube-Ss/agent-orchestra/archive/refs/heads/main.zip) et extrayez-la en entier. Examinez [le programme d’installation](install.py) et [les consignes qui seront ajoutées](runtime/instructions.md).

| Système | Installation | Stockage des clés API |
| --- | --- | --- |
| Windows | Double-cliquez sur [install.cmd](install.cmd). Le raccourci sur le bureau est facultatif. Répondez `y` à la dernière question pour ouvrir immédiatement les paramètres. | Gestionnaire d’informations d’identification |
| macOS | [Créez un environnement virtuel](docs/install.md#macos-与-linux-安装), installez `keyring` et lancez `install.py`. | Trousseau |
| Linux | Utilisez les [mêmes commandes](docs/install.md#macos-与-linux-安装). Déverrouillez le trousseau du bureau pour enregistrer des clés. | Secret Service |

Le tableau décrit l’installation par défaut pour Codex. Pour un autre client, utilisez sa [commande dédiée](docs/hosts.md#从哪里开始), par exemple `python -X utf8 install.py --host zcode`. Les consignes Codex existantes sont conservées.

Par défaut, le programme sauvegarde puis met à jour le fichier utilisateur `~/.codex/AGENTS.md`. Si vous utilisez uniquement le terminal ou MCP dès la première installation, ajoutez `--standalone` pour laisser ce fichier intact. L’installation ne vous connecte à aucun compte et n’active aucun service externe.

**Pour essayer sans clé**, téléchargez la [démo hors ligne V0.4](docs/OrchestraLab-20261222-Codex-V0.4.html) et ouvrez-la dans un navigateur. Vous pouvez simuler le choix d’une carte, l’indisponibilité d’un service et une expiration du délai. La démo n’envoie aucune tâche et ne modifie pas vos réglages.

## Créer une première carte

1. Dans les réglages des services, sélectionnez ZCode et connectez-vous dans son client. Une fois la vérification locale réussie, cliquez sur **Enable service**. Vous pouvez aussi [ajouter un autre fournisseur officiel ou une API personnalisée](docs/install.md#管理外部服务).
2. Dans **Card options**, cliquez sur **Add option**. Confiez le pilotage et l’exécution à Codex, cochez ZCode pour la relecture indépendante et donnez un nom à la carte. Vérifiez les modèles dans l’aperçu des appels et l’ordre des choix dans **Preview options**. Cliquez sur **Save all** en haut de la page.
3. Envoyez une nouvelle tâche dans une conversation Codex où le sélecteur est autorisé, puis choisissez la carte enregistrée. **Le sélecteur ne s’affiche pas si un seul choix est disponible.**

[![Codex travaille dans la conversation en cours. ZCode relit avec son modèle par défaut. L’aperçu n’envoie aucune requête.](docs/posters/01-cover.png)](docs/gallery.md)

**Save options** enregistre la liste des cartes et garde en brouillon les modifications de visibilité. Cochez les cases à droite des cartes pour [en supprimer plusieurs](docs/gallery.md#批量删除选项). Vérifiez les noms avant de confirmer. Le premier choix est protégé. Le nombre d’options et la [capacité restante](docs/install.md#预览与保存) figurent au-dessus de la liste.

Avant la configuration, la [liste des services](docs/service-sign-in.png) indique seulement « Non configuré ». Une fois le service configuré, elle affiche le mode de connexion suivi de « Désactivé » ou « Activé ». Les détails d’OpenAI distinguent la session en cours des appels indépendants. BigModel (Chine continentale) et Z.AI (international) partagent la même entrée ZCode. **Restore defaults** rétablit les services intégrés manquants en conservant vos réglages et vos cartes.

Pour passer de l’abonnement à la clé API ou inversement, ouvrez l’onglet souhaité, cliquez sur **Switch to…** puis enregistrez. Les rôles restent en place. **Désactiver directement un service supprime les cartes associées.** Pour masquer une combinaison temporairement, désactivez simplement l’option.

[Aperçu des choix](docs/option-preview.png) · [Enregistrement](docs/install.md#预览与保存) · [Clés et emplacements](docs/install.md#密钥与存储位置) · [Déclenchement et périmètre](docs/gallery.md#时机与范围) · [Éditeur complet](docs/orchestra-settings.png)

## Configurer un modèle de secours

1. Sélectionnez **Antigravity** dans les services. Choisissez un [modèle principal et un modèle de secours](docs/gallery.md#模型与额度) avec des quotas distincts, puis cliquez sur **Save all** ou **Save Antigravity settings**. Vérifiez le modèle principal dans la ligne **Saved**.
2. Désignez Antigravity pour la relecture indépendante et activez le basculement automatique pour ce rôle.

<p>
  <picture>
    <source media="(max-width: 700px)" srcset="docs/model-fallback-mobile.png">
    <img src="docs/model-fallback.png" width="100%" alt="La simulation d’un quota épuisé fait passer la relecture de Claude Opus 5.5 à Gemini Carbon pour une seule nouvelle tentative.">
  </picture>
</p>

Dans [l’aperçu des appels](docs/gallery.md#预演额度不足), simulez l’épuisement du quota du modèle principal. La relecture passe de **Claude Opus 5.5** à **Gemini Carbon**. L’aperçu n’envoie aucune requête. Une fois le résultat vérifié, cliquez sur **Save options**.

Antigravity ne fait qu’**une seule nouvelle tentative** et seulement si le service signale explicitement un quota épuisé. La tâche suivante commence de nouveau avec le modèle principal.

Pour Bailian et Ark, chaque rôle peut utiliser un modèle principal ou secondaire fixe. Les noms générés suivent le modèle choisi. Le récapitulatif des rôles indique seulement le service. L’aperçu des appels affiche le modèle et l’effort de raisonnement à part. [Comparer les noms](docs/gallery.md#按模型策略显示名称)

### Choisir le modèle d’exécution selon la tâche

Pour Bailian, Ark ou Antigravity, choisissez un modèle principal et un modèle de secours, activez **Task-based selection** et enregistrez. Si Codex dirige la tâche et qu’Ark l’exécute, la carte affiche simplement « Ark ». Le modèle qui dirige la tâche en précise la nature. L’outil compare ensuite les scores locaux et choisit un seul modèle avant l’envoi. Si les scores ne sont pas comparables, vous choisissez le modèle pour cette tâche.

[Voir l’aperçu](docs/task-fit.png) · [Règles de sélection et d’envoi en chinois](docs/install.md#智能调用)

## Clients compatibles

Le **client hôte** est celui dans lequel vous saisissez la tâche. Les cartes et les réglages sont communs, mais chaque client choisit comment poser la question. Confier une relecture à ZCode et lancer une tâche depuis ZCode sont deux opérations différentes. [Installer, désactiver ou retirer une intégration](docs/hosts.md)

| Client hôte | Mode de sélection | Points vérifiés |
| --- | --- | --- |
| Codex | Les consignes demandent un choix dans la conversation. | Premier message, suite, file d’attente, interruptions et périmètre |
| Antigravity | Question du module ou choix préalable sur le Web | Nom de l’hôte, envoi simulé, sélection et annulation via le SDK, commande de réglages |
| ZCode | Hook à l’envoi ou choix préalable sur le Web | Exécution du hook et distinction avec la CLI externe |
| WorkBuddy | Hook ou module | Commandes, fusion de la configuration et manifeste |
| Qoder | Question à l’envoi ou choix préalable sur le Web | Deux répertoires de configuration, exécution et retrait |
| TRAE | Hook global ou choix préalable sur le Web | Deux répertoires, réinstallation et préservation des réglages |
| DSH | Question du module au début du tour | Service officiel de questions, installation et retrait du module de configuration Web |
| Qwen Go (千问 Go) | Sélection manuelle par compétence, hook en entreprise | Paquet de la compétence, autorisation HTTP locale et événements |
| Doubao (豆包) | Terminal si les outils locaux sont indisponibles | Accès manuel. L’affichage automatique en conversation ordinaire reste à vérifier. |
| Doubao Office (豆包办公) | Compétence manuelle avec les droits locaux | Structure des paquets de compétence et de module, page de réglages locale |

**Choisir avant que le modèle reçoive la tâche.** Installez Antigravity avec `--antigravity web`. Les hooks utilisateur de ZCode, WorkBuddy, Qoder et TRAE acceptent `--picker web`. Le client doit attendre la fin du hook. Il détermine à quel moment la question apparaît dans la conversation. Si une seule option est disponible, le sélecteur est ignoré.

**Tâches longues dans Codex.** Par défaut, une demande humaine déclenche au plus une question. Les appels d’outils et la compression du contexte ne la répètent pas. Chaque nouvelle demande est évaluée selon les [règles de déclenchement et de périmètre](docs/install.md#第一次打开).

**Autres accès.** Dans le terminal, `agent-orchestra choose` et `agent-orchestra web` permettent un choix manuel. `agent-orchestra run` demande une confirmation à chaque étape. Les autres clients peuvent utiliser [les menus et formulaires MCP](docs/install.md#终端网页和其他宿主).

### Couverture des tests

[Les tests de main](https://github.com/Icecube-Ss/agent-orchestra/actions/workflows/portable.yml?query=branch%3Amain) couvrent Windows, macOS 15 Intel et Ubuntu avec Python 3.10 et 3.13, soit six combinaisons. Chacune vérifie l’installation, la réinstallation, 74 tests unitaires et la création du paquet hors ligne. Des demandes de relecture simulées couvrent 12 points d’entrée MCP pour les 10 clients ci-dessus. Python 3.13 teste aussi le SDK Antigravity et l’API de questions DSH. Sous Ubuntu avec Python 3.13 s’ajoutent les interactions dans le navigateur et le paquet du module DSH.

Les tests utilisent des messages synthétiques et des services locaux simulés. **Ils ne comportent ni connexion réelle à chaque client de bureau ni appel facturé.** Le SDK Antigravity sans interface graphique a annulé l’envoi au moment de la confirmation. Le service de relecture simulé n’a rien reçu. Un client de test distinct a autorisé explicitement un envoi unique. [Résultats et étapes de reproduction](docs/verification.md)

## Utilisation des services externes

La vue d’utilisation, en haut à droite, comptabilise **uniquement les appels aux services externes**. Sous la carte thermique annuelle, la date et le total du jour sont affichés par défaut selon l’heure locale. Survolez une autre date pour voir ses détails. En quittant la carte, vous revenez à aujourd’hui. Choisissez **Today** pour consulter le nombre d’appels du jour et la part de chaque modèle. Les vues sur 7 et 30 jours indiquent les tendances et la répartition par modèle. Le total annuel reste inchangé.

Le graphique en aires montre le total des jetons déclarés chaque jour par les services externes. La courbe lissée passe par chaque valeur quotidienne. Survolez un point, touchez-le ou utilisez les flèches gauche et droite pour consulter une journée. Un trait orange en pointillé indique une activité sans décompte de jetons. L’illustration utilise des données fictives.

<picture>
  <source media="(max-width: 600px)" srcset="docs/analytics-en-mobile.png">
  <img src="docs/analytics-en.png" width="100%" alt="Carte thermique annuelle, évolution sur 30 jours et part de chaque modèle. Les appels avec et sans décompte de jetons sont distingués.">
</picture>

[7 jours avec le détail quotidien](docs/orchestra-usage-en.png) · [30 jours](docs/analytics-en.png) · [Vue mobile](docs/orchestra-usage-en-mobile.png)

**Quand les chiffres changent-ils ?** Une requête apparaît d’abord en cours, puis entre dans le total une fois terminée. Par défaut, la page visible vérifie les données toutes les 10 secondes. Une actualisation manuelle est possible. Le détail quotidien distingue le fournisseur du modèle, par exemple `Ark / deepseek-v4-1-flash-261214`.

**Pourquoi la page est-elle vide ?** Cela peut arriver après l’installation ou si vous utilisez uniquement l’hôte. Un appel sans décompte de jetons reste comptabilisé et signalé séparément. L’outil n’importe pas automatiquement les conversations passées ni les factures. Consultez le fournisseur pour l’utilisation de l’hôte, les soldes et les factures complètes. [Périmètre et nettoyage](docs/install.md#本机统计)

## Confidentialité et aide

- Les services externes reçoivent les éléments nécessaires à leur étape. Les tâches et les tests de connexion peuvent être facturés. En cas d’échec, l’outil ne change pas automatiquement de mode de facturation.
- Les clients officiels gèrent la connexion aux abonnements. Gardez privés vos liens de réglages locaux, clés, fichiers de configuration bruts et bases de données d’utilisation. [Données et autorisations](docs/install.md#数据与权限)
- [Dépannage](docs/install.md#第一次打开) · [Migration et retour en arrière](docs/install.md#迁移与回滚) · [Désactivation et désinstallation](docs/install.md#停用与卸载) · [Conception multiplateforme](docs/portable-design.md)
- Projet maintenu par [Icecube-Ss](https://github.com/Icecube-Ss). Posez vos questions dans les [Issues](https://github.com/Icecube-Ss/agent-orchestra/issues), proposez vos changements par [pull request](CONTRIBUTING.md) et [signalez les problèmes sensibles en privé](SECURITY.md).

## Usage commercial et licence

Le code source est publié sous la [licence d’utilisation non commerciale Agent Orchestra 1.0](LICENSE). Elle autorise, selon ses conditions, l’apprentissage personnel, l’enseignement non commercial, la recherche et les échanges communautaires. Toute redistribution doit conserver la mention de copyright et la licence intégrale, et indiquer les modifications.

**Tout usage commercial nécessite l’autorisation écrite préalable de l’auteur.** Pour une utilisation professionnelle interne, une intégration commerciale, un service payant ou une livraison à un client, écrivez à [johnicessss@gmail.com](mailto:johnicessss@gmail.com) en indiquant l’entité utilisatrice, la version, l’usage prévu et son périmètre.
