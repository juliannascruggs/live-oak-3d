import unreal
les=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
acts=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
box_min=None;box_max=None
for a in acts:
    if isinstance(a,unreal.StaticMeshActor):
        o,e=a.get_actor_bounds(False)
        mn=o-e; mx=o+e
        box_min=mn if box_min is None else unreal.Vector(min(box_min.x,mn.x),min(box_min.y,mn.y),min(box_min.z,mn.z))
        box_max=mx if box_max is None else unreal.Vector(max(box_max.x,mx.x),max(box_max.y,mx.y),max(box_max.z,mx.z))
c=(box_min+box_max)*0.5; size=(box_max-box_min)
unreal.log(f'ACE bounds min={box_min} max={box_max} n={len(acts)}')
cam=unreal.Vector(c.x-size.x*0.9, c.y-size.y*1.4, c.z+size.z*1.6+1500)
rot=unreal.MathLibrary.find_look_at_rotation(cam,c)
les.set_level_viewport_camera_info(cam,rot)
