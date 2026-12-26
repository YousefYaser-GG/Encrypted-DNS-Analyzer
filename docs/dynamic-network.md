# Experiment 01 | Network conditions

Start AdGuard Home and the fixture using your existing lab configuration. The controlled
profile needs alpha.lab.test, beta.lab.test and gamma.lab.test to return 198.51.100.42.
The benchmark goes through the relay at 10.77.0.1. Use the existing local certificate.
Leave both the dashboard and worker running as the normal Ubuntu user.

Run the worker in a terminal from the project directory.

~~~bash
source .venv/bin/activate
python -m edns_analyzer.lab_worker
~~~

In a second terminal run the dashboard.

~~~bash
bash scripts/start_dashboard.sh
~~~

Open Experiments → Network conditions. Approve sudo requests only in the worker terminal.
Start with One preset → Normal → 5 queries. This is 20 measured attempts excluding the
four protocol readiness checks. Completion can be below 100% even when a job finishes.

| Mode | Result of one launch |
| --- | --- |
| One preset | One of the six reference conditions |
| Custom | One run with 0–300 ms added RTT and 0–10% random loss per direction |
| Full suite | Six distinct runs with a common suite ID |

In Custom, 75 ms and 2.5% means 37.5 ms added on each direction with independent
2.5% loss on each direction. A 0/0 profile requires two unshaped lab interfaces.
The launcher reads edns-host immediately before measurement. The runner reads
edns-ns in the namespace. The program compares each configuration to the plan.
This checks configuration at the start. Actual DNS latency and completion may vary.
The new network_verification field in metadata.json records both checks.

## Results

Select a saved suite. An empty scenario filter displays all its recorded conditions.
A partial suite only shows completed measurements. Individual historical runs without
a suite ID remain separate. Choose Compare older runs manually to view them side by side.
Verify comparable settings before interpreting any differences. The chart, summary, download and replay follow the selection.
Latency and nearest-rank P95 use successful requests. Completion uses all attempts.
QPS divides completed requests by the timed duration of that protocol batch.
No duration means no QPS value. A low number of queries makes P95 sensitive to outliers.

## Offline checks

These commands validate the code and print the plan without starting the lab.

~~~bash
python -m pytest tests/test_dynamic_network.py
EDNS_PLAN_ONLY=1 EDNS_MODE=full bash scripts/run_network_suite.sh
EDNS_PLAN_ONLY=1 EDNS_MODE=custom EDNS_RTT_MS=75 EDNS_LOSS_PCT=2.5 bash scripts/run_network_suite.sh
~~~

Run live network scenarios through the worker or scripts/run_network_suite.sh.
The standalone CLI does not create the lab. A labelled run needs the launcher's
host readback. If verification fails, check the worker log and compare the actual
qdisc lines to the requested settings. Avoid concurrent changes to the lab during a run.
