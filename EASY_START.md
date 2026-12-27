# Encrypted DNS Analyzer

## Open the four experiments in your browser

Download the repository ZIP from GitHub and extract it. Open **Open_DNS_Analyzer.html** in Edge, Chrome or Firefox with JavaScript enabled. The standalone file also works when shared by itself. Download it first if your email or GitHub shows the source code. Switch languages with the button at the top.

The viewer uses measured summaries from 26 December 2026. It works offline. It contains no private keys, executable DNS services or external resources. Each tab offers filters and a CSV export of the current selection. The worker count refers to concurrent client workers. The UDP reference has no persistent session. The matched default and explicit TCP_NODELAY off cases come from different experiments. This file is a snapshot and will not change after new runs.

## Open the Streamlit application

Use a writable, extracted folder and Python 3.12. The first run installs packages from the Python package index into a dedicated environment under .tmp. When setup succeeds, later launches reuse that environment. A path or dependency change triggers setup again. The starter copies complete standard samples from sample_results only if their run folders are absent. Earlier sample runs can differ from the four studies in the standalone viewer.

- Windows users can double-click **Start_Dashboard.cmd**. If Python is unavailable, the launcher opens the standalone viewer.
- On macOS, Linux or WSL, run **python3 start_dashboard.py** in the project folder. On Ubuntu, install the matching python3-venv package if venv support is missing.
- If you already have the project's environment activated, run **python start_dashboard.py --current-env** to skip installation. Use **--no-samples** to skip importing samples and **--no-browser** to print the address only.
- Keep the terminal open. Use the printed local URL if the browser does not open automatically. The launcher chooses an available loopback port from 8501 to 8520. Press Ctrl+C in that terminal to stop.

## Collect new measurements

Use the existing Ubuntu or WSL2 lab guide in the original README. Install the project environment in .venv for the network suite. Live tests require local DNS services, the correct forwarding configuration and a locally trusted certificate. The launcher does not install or reconfigure those services. Never copy the original machine's private key. Do not run the dashboard as root.

The standard research sequence uses the local fixture, AdGuard Home and, for resolver comparisons, dnsproxy. The network experiment also uses the lab worker in a separate interactive terminal. Cache trials require the updated fixture and appropriately configured caches. Keep the benchmark services on the same lab host. Review the recorded results on any device using the standalone file.

## فتح المشروع بالعربي

1. نزّل المشروع من GitHub عن طريق Code ثم Download ZIP وفك الضغط.
2. افتح Open_DNS_Analyzer.html في المتصفح واضغط على العربية. هتقدر تراجع التجارب الأربع وتغيّر الفلاتر وتنزل جدول النتائج من غير تثبيت أي برامج إضافية.
3. لتشغيل واجهة Streamlit الكاملة على ويندوز، ثبّت Python 3.12 وافتح Start_Dashboard.cmd. أول تشغيل يحتاج إنترنت لتنزيل المكتبات. سيب التيرمينال مفتوح وافتح الرابط اللي هيظهر فيه لو المتصفح ما فتحش تلقائيًا.
4. التجارب الحية محتاجة إعداد المختبر على Linux أو WSL2. ما تبعتش الشهادات الخاصة أو المفاتيح مع المشروع.
