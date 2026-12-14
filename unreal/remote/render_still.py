"""Render a still without depending on the level editor viewport or focus."""
import unreal
from pathlib import Path


def render(filename, eye, target, horizontal_fov, width, height):
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = editor.get_editor_world()
    if world.get_path_name() != '/Game/DesignStudio/House.House' or editor.get_game_world():
        raise RuntimeError('Open DesignStudio/House and stop Play before rendering')
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    map_clean = not unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()
    eye, target = unreal.Vector(*eye), unreal.Vector(*target)
    actor = actors.spawn_actor_from_class(unreal.SceneCapture2D, eye, unreal.MathLibrary.find_look_at_rotation(eye, target), transient=True)
    callback = None
    dest = Path(filename)
    changes = []

    def set_light(component, name, value):
        original = component.get_editor_property(name)
        changes.append((component, name, original))
        component.set_editor_property(name, value)

    def restore_lights():
        for component, name, value in reversed(changes):
            component.set_editor_property(name, value)

    try:
        for light in actors.get_all_level_actors():
            if isinstance(light, unreal.DirectionalLight):
                sun = light.get_component_by_class(unreal.DirectionalLightComponent)
                set_light(sun, 'light_source_angle', 1.0)
            if isinstance(light, unreal.SkyLight):
                sky = light.get_component_by_class(unreal.SkyLightComponent)
                # Real-time sky capture is substantially bluer than the desired
                # interior bounce. Correct irradiance, not the background sky.
                set_light(sky, 'light_color', unreal.Color(r=255,g=244,b=221,a=255))
                set_light(sky, 'intensity', sky.get_editor_property('intensity')*.87)
        view = actor.get_component_by_class(unreal.SceneCaptureComponent2D)
        view.set_editor_property('capture_every_frame', False)
        view.set_editor_property('capture_on_movement', False)
        view.set_editor_property('always_persist_rendering_state', True)
        view.set_editor_property('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        view.set_editor_property('fov_angle', horizontal_fov)
        # Keep exposure adjustments local to the still, not the owner's editor viewport.
        settings = view.get_editor_property('post_process_settings')
        for name, value in {
            'local_exposure_highlight_contrast_scale': 0.62,
            'local_exposure_shadow_contrast_scale': 0.90,
            'auto_exposure_bias': -0.35,
            # Add midtone separation without crushing the shadows or tinting whites.
            'color_contrast_midtones': unreal.Vector4(1.12, 1.12, 1.12, 1.0),
            'white_temp': 6000.0,
            # Correct indirect cyan in shadow and midtones. Leave the sky and
            # sunlit highlights out of the strongest part of this correction.
            'color_gain': unreal.Vector4(1.16, 1.015, .91, 1.0),
            'color_gain_midtones': unreal.Vector4(1.22, 1.0, .88, 1.0),
            'color_gain_shadows': unreal.Vector4(1.15, 1.0, .90, 1.0),
            'dynamic_global_illumination_method': unreal.DynamicGlobalIlluminationMethod.LUMEN,
            'reflection_method': unreal.ReflectionMethod.LUMEN,
            'lumen_final_gather_quality': 2.0,
            'lumen_reflection_quality': 2.0,
        }.items():
            settings.set_editor_property('override_'+name, True)
            settings.set_editor_property(name, value)
        view.set_editor_property('post_process_settings', settings)
        view.set_editor_property('post_process_blend_weight', 1.0)
        texture = unreal.RenderingLibrary.create_render_target2d(world,width,height,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        view.set_editor_property('texture_target', texture)
        frame = 0

        def finish(_dt):
            nonlocal frame
            frame += 1
            try:
                # A non-realtime level editor does not tick SceneCapture every frame.
                view.capture_scene()
                if frame < 32:
                    return
                tmp = dest.with_name(dest.stem+'.part.png')
                unreal.RenderingLibrary.export_render_target(world, texture, str(tmp.parent), tmp.name)
                tmp.replace(dest)
            except Exception:
                cleanup()
                raise
            cleanup()

        def cleanup():
            unreal.unregister_slate_post_tick_callback(callback)
            try:
                restore_lights()
            finally:
                actors.destroy_actor(actor)
                # Capture and restoring light settings mark the map dirty even
                # though the final state is unchanged. Never save preexisting edits.
                if map_clean:
                    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, False)

        callback = unreal.register_slate_post_tick_callback(finish)
    except Exception:
        try:
            restore_lights()
        finally:
            actors.destroy_actor(actor)
        raise
