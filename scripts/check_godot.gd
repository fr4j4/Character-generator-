extends SceneTree
# Run in a clean directory with a minimal project.godot.
func _initialize():
 call_deferred("check")

func check():
 var args=OS.get_cmdline_user_args()
 var loader=GLTFDocument.new()
 var state=GLTFState.new()
 if loader.append_from_file(args[0],state)!=OK:
  quit(1)
  return
 var model=loader.generate_scene(state)
 root.add_child(model)
 var rigs=model.find_children("*","Skeleton3D",true,false)
 if rigs.size()!=1 or rigs[0].get_bone_count()!=53:
  quit(2)
  return
 var triangles=0
 var count=0
 for obj in model.find_children("*","MeshInstance3D",true,false):
  if not obj.skin or obj.get_node_or_null(obj.skeleton)!=rigs[0]:
   quit(3)
   return
  count+=1
  for surface in obj.mesh.get_surface_count():
   triangles+=obj.mesh.surface_get_array_index_len(surface)/3
 var players=model.find_children("*","AnimationPlayer",true,false)
 var clips=[]
 for player in players:
  for clip in player.get_animation_list():
   clips.append(clip)
   var bone=rigs[0].find_bone("LeftLowerArm")
   var start=rigs[0].get_bone_pose_rotation(bone)
   player.play(clip)
   player.advance(player.get_animation(clip).length/2)
   if start.angle_to(rigs[0].get_bone_pose_rotation(bone))<0.2:
    quit(4)
    return
 if "--demo" in args and clips.is_empty():
  quit(5)
  return
 print("OK ",count," meshes, ",triangles," triangles, 53 bones, clips ",clips)
 model.free()
 quit(0 if count>0 and triangles>0 else 6)
