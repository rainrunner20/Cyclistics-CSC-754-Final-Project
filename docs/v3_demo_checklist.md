# Final bounded demo and related work

## Four related papers (added after pilot; not original algorithm provenance)
- Conway, Cheng, Peters & Lownes (2013), Characteristics of Multimodal Conflicts in Urban On-Street Bicycle Lanes. https://doi.org/10.3141/2387-11 — NYC field motivation and obstruction types. Publisher abstract checked.
- Chen, Li, Wang & Jiang (2018; online 2016), Evaluating bicycle–vehicle conflicts and delays on urban streets with bike lane and on-street parking. https://doi.org/10.1080/19427867.2016.1207365 — cellular traffic models and delay/conflict measures. Abstract and bibliographic records checked; do not claim replication.
- Kim, Kwon, Park & Eun (2016), Dynamic Vehicular Route Guidance Using Traffic Prediction Information. https://doi.org/10.1155/2016/3727865 — predictive versus simpler routing, varying traffic and compliance. Full text accessible; our controller is a different algorithm.
- Sargent (2013), Verification and validation of simulation models. https://doi.org/10.1057/jos.2012.20 — conceptual, implementation, data and operational validity. Abstract and bibliographic record checked.

## Demo order
1. Open native NetLogo V3 and show demand, wait/detour, crew and conservation.
2. Run python -m cyclistics.v3_server and visit http://127.0.0.1:8000/research.html. Run or import the report, filter sensitivity/holdout/robustness, inspect a negative result and replay it. Save JSON, raw CSV, paired CSV, manifest and SVG before closing. API runs use a temporary directory; CLI retains files.
3. Java: supply compatible external DEVS-Suite JAR and run the command at devs.html. Import actual output; show departure times and summary. No claim of live Java-NetLogo coupling or full transitions.
4. Vision: follow docs/three_extensions_demo.md using authorized images and private key. Human review and real detection evaluation are required. ArcGIS viewer accepts checked real coordinates, not schematic cells.
5. Report results and limitations. Keep V1/V2 conflict evidence separate from V3.

## Pilot checkpoint
GitHub Actions run 47235652084: 309 runs, 5.789 s batch wall time on that runner. Held-out mean cost: wait policies 46531.33; detour FIFO, detour priority and adaptive all 4867 (three seeds). All six count treatments tied on cost in the pilot. 15-second lookahead had higher cost in two of three seeds vs 45 seconds; 30/60/120 tied. These are exploratory synthetic results, not proof of superiority or equivalence. The full study is a separate execution. Do not tune to erase ties.

## Scope freeze
No Q-learning, LSTM, new simulation framework, live co-simulation or formal Parallel DEVS. Existing models and their evidence preserved. Real inference and Java external runtime still require local inputs. Browser scripts need functional manual verification beyond syntax checks.
