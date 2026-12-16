"""Import and capture a snapshot in the scratch editor, then reload its clean map."""
import uuid


def run(folder, eye, target, fov, width, height):
    root = Path(folder)
    prefix = '/Game/PublicRender/Job_' + uuid.uuid4().hex
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    assert Path(unreal.Paths.get_project_file_path()).name == 'DesignEaseStill.uproject'
    assert editor.get_editor_world().get_path_name() == '/Game/DesignStudio/House.House'
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    source = manager.create_source_data(str(root/'mesh.glb'))
    opts = unreal.ImportAssetParameters()
    opts.set_editor_property('is_automated', True)
    done = root/'still.png'
    def reset():
        levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        assert levels.load_level('/Game/DesignStudio/House')
        if unreal.EditorAssetLibrary.does_directory_exist(prefix):
            unreal.EditorAssetLibrary.delete_directory(prefix)
    try:
        assert manager.import_scene(prefix, source, opts)
        render(str(done), eye, target, fov, width, height)
    except Exception:
        reset()
        raise
    ticks = 0
    def finish(_dt):
        nonlocal ticks
        ticks += 1
        if not done.exists() and ticks < 1800:
            return
        unreal.unregister_slate_post_tick_callback(callback)
        reset()
        if done.exists():
            (root/'ready').touch()
    callback = unreal.register_slate_post_tick_callback(finish)
