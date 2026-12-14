# Driving Unreal on Julianna's MacBook (for Ace)
- Reach: ~/.hermes/bin/laptop-ssh '<cmd>' (julianna@100.87.159.42, Ace key from 1Password item 5656qwiwrl34f7dwtp26uiqrom).
- Engine: /Users/Shared/Epic Games/UE_5.9 (UE 5.9.0). Xcode 26.3 + Metal Toolchain installed (UE needed Xcode on first editor launch).
- Project: ~/AceUnreal/LiveOak/LiveOak.uproject; level /Game/DesignStudio/House (imported headless with unreal/build_level.py via -run=pythonscript).
- Live control: Remote Control HTTP on the laptop at 127.0.0.1:30010 (localhost only; reach it via laptop-ssh curl). Settings MUST live in Config/DefaultRemoteControl.ini (class config=RemoteControl), not DefaultEngine.ini:
  bRestrictServerAccess=True, bEnableRemotePythonExecution=True, bAllowConsoleCommandRemoteExecution=True, bAllowAnyRemoteFunctionCall=True
- Run Python in the live editor: PUT /remote/object/call {objectPath:/Script/PythonScriptPlugin.Default__PythonScriptLibrary, functionName:ExecutePythonCommand, parameters:{PythonCommand:"exec(open('/path.py').read())"}}
- Screen: vnc_do.py (Screen Sharing, laptop login from 1Password) for screenshots/clicks.

## LiveOak stability maintenance
- This project uses ordinary static-mesh rendering (`r.Nanite.ProjectEnabled=0` and `r.Nanite=0` in DefaultEngine.ini). After a restart, read both CVars and verify the loaded House with a real capture. LiveOak hit Nanite's 2 GB root-page pool limit; allocating a larger streaming pool cannot fix it.
- Use `PYTHONPATH=pipeline python3 unreal/remote/run_stability_maintenance.py` from the repo when no render or sync is running. It plans from the saved asset registry and loaded House, preserves the current and newest rollback revision plus dependencies, quits a clean editor, and archives only the approved generated revision directories outside Content. It will not free laptop disk space until archives are separately removed. Do not force-delete full revision directories in the live render call: Unreal performs per-asset reference/GC work and can stall the editor for minutes.
- Render requests relaunch a missing editor and retry once after an unexpected exit. Verify the new process, saved map and actual capture, not only `/remote/info`. Keep the HTTP listener loopback-only; the port-specific socket reuse setting prevents a rapid restart failing to bind after the old connections close.
