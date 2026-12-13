# Design Studio → Unreal (operator notes)

Download the Unreal package from Files and unzip it privately. It includes a meter-scale GLB with embedded textures, design metadata (including available product URLs), and a design JSON backup. The manifest describes the scene and player-start position. Nothing is uploaded on export. Product links remain in the GLB extras and JSON; Unreal may not surface arbitrary glTF extras in its asset UI.

In a clean Unreal Engine 5.5+ project, enable Interchange/glTF support, Python Editor Script Plugin, and Editor Scripting Utilities. In the editor run `py "/absolute/path/to/build_level.py"` in the Output Log. The script creates `/Game/DesignStudio/House`, imports the GLB as a scene, adds lighting and a Player Start, and saves. Start with a clean project; the script refuses to overwrite an existing DesignStudio folder. Verify the imported hierarchy and scale, texture appearance, collision and Play behavior before handing off. No promise of playable collision until this check runs.

Unreal is not installed on the build Mac; available disk is about 5 GB, below the roughly 60 GB or more needed. The package can be generated and inspected without Unreal. Run the import on an Unreal-equipped machine; do not ask the designer to learn Unreal.
