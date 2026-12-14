# Driving Unreal on Julianna's MacBook (for Ace)
- Reach: ~/.hermes/bin/laptop-ssh '<cmd>' (julianna@100.87.159.42, Ace key from 1Password item 5656qwiwrl34f7dwtp26uiqrom).
- Engine: /Users/Shared/Epic Games/UE_5.9 (UE 5.9.0). Xcode 26.3 + Metal Toolchain installed (UE needed Xcode on first editor launch).
- Project: ~/AceUnreal/LiveOak/LiveOak.uproject; level /Game/DesignStudio/House (imported headless with unreal/build_level.py via -run=pythonscript).
- Live control: Remote Control HTTP on the laptop at 127.0.0.1:30010 (localhost only; reach it via laptop-ssh curl). Settings MUST live in Config/DefaultRemoteControl.ini (class config=RemoteControl), not DefaultEngine.ini:
  bRestrictServerAccess=True, bEnableRemotePythonExecution=True, bAllowConsoleCommandRemoteExecution=True, bAllowAnyRemoteFunctionCall=True
- Run Python in the live editor: PUT /remote/object/call {objectPath:/Script/PythonScriptPlugin.Default__PythonScriptLibrary, functionName:ExecutePythonCommand, parameters:{PythonCommand:"exec(open('/path.py').read())"}}
- Screen: vnc_do.py (Screen Sharing, laptop login from 1Password) for screenshots/clicks.
