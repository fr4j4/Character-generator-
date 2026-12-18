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
 var model=loader.generate_scene(state,48.0 if "--speech" in args else 30.0)
 root.add_child(model)
 var rigs=model.find_children("*","Skeleton3D",true,false)
 if rigs.size()!=1:
  quit(2)
  return
 var rig=rigs[0]
 var bones=rig.get_bone_count()
 var head=rig.find_bone("Head")
 var facial=0
 for part in ["Jaw","LeftEye","RightEye"]:
  var idx=rig.find_bone(part)
  if idx>=0:
   if head<0 or rig.get_bone_parent(idx)!=head:
    quit(2)
    return
   facial+=1
 if facial not in [0,3] or bones!=53+facial:
  quit(2)
  return
 var skin_shapes=0
 var triangles=0
 var count=0
 for obj in model.find_children("*","MeshInstance3D",true,false):
  if not obj.skin or obj.get_node_or_null(obj.skeleton)!=rigs[0]:
   quit(3)
   return
  if obj.name=="01 Rostro · Piel":
   if "--portrait" in args:
    var colors=obj.mesh.surface_get_arrays(0)[Mesh.ARRAY_COLOR]
    var mat=obj.mesh.surface_get_material(0)
    if colors==null or colors.size()!=obj.mesh.surface_get_array_len(0) or not mat.vertex_color_use_as_albedo:
     quit(8)
     return
   skin_shapes=obj.get_blend_shape_count()
   if facial:
    for morph in ["eyeBlinkLeft","eyeBlinkRight","mouthSmileLeft","mouthSmileRight"]:
     if obj.find_blend_shape_by_name(morph)<0:
      quit(7)
      return
  count+=1
  for surface in obj.mesh.get_surface_count():
   triangles+=obj.mesh.surface_get_array_index_len(surface)/3
 if skin_shapes!=(31 if facial else 0):
  quit(7)
  return
 var players=model.find_children("*","AnimationPlayer",true,false)
 var clips=[]
 for player in players:
  for clip in player.get_animation_list():
   clips.append(clip)
   var anim=player.get_animation(clip)
   player.play(clip)
   player.advance(0)
   if clip=="Hablar":
    var jaw_keys=0
    var shape_keys=0
    for track in anim.get_track_count():
     var path=anim.track_get_path(track)
     if anim.track_get_key_count(track)<2:continue
     if anim.track_get_type(track)==Animation.TYPE_ROTATION_3D and path.get_subname_count() and path.get_subname(0)=="Jaw":
      jaw_keys+=1
     elif anim.track_get_type(track)==Animation.TYPE_BLEND_SHAPE:
      shape_keys+=1
    if not facial or not jaw_keys or not shape_keys:
     quit(9)
     return
    player.advance(anim.length/2)
    continue
   if clip.begins_with("pose_"):
    # A single hand pose can be static and never moves the elbow.
    var hand_tracks=0
    for track in anim.get_track_count():
     if anim.track_get_type(track)!=Animation.TYPE_ROTATION_3D:continue
     var path=anim.track_get_path(track)
     if path.get_subname_count()==0:continue
     var name=String(path.get_subname(0))
     if name.ends_with("Proximal") and rigs[0].find_bone(name)>=0 and anim.track_get_key_count(track)>0:
      hand_tracks+=1
    if hand_tracks==0:
     quit(4)
     return
    player.advance(anim.length/2)
    continue
   var bone=rigs[0].find_bone("LeftLowerArm")
   var start=rigs[0].get_bone_pose_rotation(bone)
   player.advance(anim.length/2)
   if start.angle_to(rigs[0].get_bone_pose_rotation(bone))<0.2:
    quit(4)
    return
 if ("--demo" in args and "Prueba_movimiento" not in clips) or ("--speech" in args and "Hablar" not in clips):
  quit(5)
  return
 print("OK ",count," meshes, ",triangles," triangles, ",bones," bones, ",skin_shapes," facial shapes, clips ",clips)
 model.free()
 quit(0 if count>0 and triangles>0 else 6)
