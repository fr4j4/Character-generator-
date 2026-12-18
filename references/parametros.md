# Catálogo de los 108 controles

Los valores son intensidades. La estatura se expresa en centímetros. Los demás controles se centran en 1. El valor inicial de una plantilla puede diferir del neutro. Para conservar la identidad, leer la receta antes de sustituir un valor. La ropa cubre parte del cuerpo, por lo que algunos ajustes actúan sobre la silueta de las prendas.

Las claves con guion bajo en JSON usan un guion simple en el comando. Por ejemplo, `eye_size` se cambia con `--eye-size`. Para subir un párpado o una comisura, empezar cerca de 1 y verificar un retrato. Para aumentar la pendiente del hombro, subir `shoulder_slope`. Los extremos de varios ajustes sobre la misma zona pueden ocasionar intersecciones.

## Cuerpo

| Zona | Clave JSON | Efecto | Rango |
|---|---|---|---|
| General | `height` | Estatura | 145–210 |
| General | `build` | Contextura | 0.85–1.17 |
| General | `adiposity` | Volumen de tejido adiposo | 0.9–1.1 |
| General | `muscle` | Desarrollo muscular | 0.9–1.1 |
| Cabeza y cuello | `head_scale` | Tamaño global de la cabeza | 0.94–1.06 |
| Cabeza y cuello | `head_breadth` | Ancho del cráneo | 0.94–1.06 |
| Cabeza y cuello | `neck_width` | Ancho del cuello | 0.9–1.1 |
| Cabeza y cuello | `neck_depth` | Profundidad del cuello | 0.9–1.1 |
| Brazos | `shoulders` | Separación de hombros | 0.88–1.12 |
| Brazos | `shoulder_slope` | Inclinación de hombros | 0.9–1.1 |
| Brazos | `upper_arm` | Grosor del brazo | 0.88–1.12 |
| Brazos | `forearm` | Grosor del antebrazo | 0.88–1.12 |
| Brazos | `hand_size` | Tamaño de mano | 0.92–1.08 |
| Torso | `chest_width` | Ancho del tórax | 0.9–1.1 |
| Torso | `chest_depth` | Proyección del pecho | 0.9–1.1 |
| Torso | `chest_height` | Altura del pecho | 0.9–1.1 |
| Torso | `back_curve` | Curvatura de la espalda | 0.9–1.1 |
| Torso | `waist` | Ancho de cintura | 0.88–1.12 |
| Torso | `abdomen` | Proyección del abdomen | 0.88–1.12 |
| Tren inferior | `hips` | Separación de caderas | 0.88–1.12 |
| Tren inferior | `seat` | Proyección de glúteos | 0.9–1.1 |
| Tren inferior | `thighs` | Volumen de muslos | 0.88–1.12 |
| Tren inferior | `calves` | Volumen de pantorrillas | 0.88–1.12 |
| Tren inferior | `foot_size` | Tamaño del pie | 0.92–1.08 |

## Rostro

| Zona | Clave JSON | Efecto | Rango |
|---|---|---|---|
| Contorno | `face` | Ancho general del rostro | 0.9–1.1 |
| Contorno | `face_height` | Altura del rostro | 0.9–1.1 |
| Contorno | `profile` | Convexidad del perfil | 0.9–1.1 |
| Contorno | `forehead_height` | Altura frontal | 0.9–1.1 |
| Contorno | `forehead_slope` | Inclinación de frente | 0.9–1.1 |
| Ojos | `eye_spacing` | Separación de ojos | 0.94–1.06 |
| Ojos | `eye_size` | Tamaño ocular | 0.9–1.1 |
| Ojos | `eye_height` | Posición vertical de ojos | 0.9–1.1 |
| Ojos | `eye_depth` | Profundidad ocular | 0.9–1.1 |
| Ojos | `eye_tilt` | Inclinación de ojos | 0.9–1.1 |
| Cejas | `brow_height` | Altura de cejas | 0.9–1.1 |
| Cejas | `brow_span` | Longitud de cejas | 0.9–1.1 |
| Cejas | `brow_spacing` | Separación de cejas | 0.9–1.1 |
| Cejas | `brow_arch` | Arco de cejas | 0.9–1.1 |
| Orejas | `ear_size` | Tamaño de oreja | 0.9–1.1 |
| Orejas | `ear_height` | Posición vertical de oreja | 0.9–1.1 |
| Orejas | `ear_flare` | Separación del cráneo | 0.9–1.1 |
| Mejillas | `cheeks` | Volumen de mejillas | 0.94–1.06 |
| Mejillas | `cheek_height` | Altura de mejillas | 0.9–1.1 |
| Mejillas | `malar_width` | Ancho de pómulos | 0.9–1.1 |
| Mejillas | `malar_height` | Altura de pómulos | 0.9–1.1 |
| Mejillas | `malar_depth` | Proyección de pómulos | 0.9–1.1 |
| Nariz | `nose` | Proyección nasal | 0.8–1.2 |
| Nariz | `nose_width` | Ancho nasal | 0.9–1.1 |
| Nariz | `nose_height` | Posición vertical nasal | 0.9–1.1 |
| Nariz | `nose_pitch` | Rotación nasal | 0.9–1.1 |
| Boca | `mouth` | Ancho de boca | 0.9–1.1 |
| Boca | `mouth_height` | Posición vertical de boca | 0.9–1.1 |
| Boca | `mouth_depth` | Proyección de boca | 0.9–1.1 |
| Boca | `mouth_tilt` | Inclinación de la línea de labios | 0.9–1.1 |
| Mandíbula | `jaw` | Ancho mandibular | 0.87–1.12 |
| Mandíbula | `jaw_height` | Altura de ángulo mandibular | 0.9–1.1 |
| Mandíbula | `jaw_depth` | Proyección mandibular | 0.9–1.1 |
| Mandíbula | `chin_width` | Ancho de mentón | 0.9–1.1 |
| Mandíbula | `chin_height` | Altura de mentón | 0.9–1.1 |
| Mandíbula | `chin_depth` | Proyección de mentón | 0.9–1.1 |

## Detalle

| Zona | Clave JSON | Efecto | Rango |
|---|---|---|---|
| Ojos | `iris_size` | Diámetro de iris | 0.9–1.1 |
| Ojos | `pupil_size` | Diámetro de pupila | 0.9–1.1 |
| Ojos | `upper_lid` | Curvatura del párpado superior | 0.9–1.1 |
| Ojos | `lower_lid` | Curvatura del párpado inferior | 0.9–1.1 |
| Ojos | `lid_crease` | Altura del pliegue palpebral | 0.9–1.1 |
| Ojos | `eye_inner` | Altura del lagrimal | 0.9–1.1 |
| Ojos | `eye_outer` | Altura del canto externo | 0.9–1.1 |
| Ojos | `lash_length` | Longitud de pestañas | 0.9–1.1 |
| Cejas | `brow_thickness` | Grosor de cejas | 0.9–1.1 |
| Cejas | `brow_tail` | Altura de la cola | 0.9–1.1 |
| Cejas | `brow_peak` | Ubicación del arco | 0.9–1.1 |
| Cejas | `brow_ridge` | Proyección del arco superciliar | 0.9–1.1 |
| Nariz | `root_width` | Ancho de raíz nasal | 0.9–1.1 |
| Nariz | `root_depth` | Profundidad de raíz nasal | 0.9–1.1 |
| Nariz | `bridge_width` | Ancho de puente | 0.9–1.1 |
| Nariz | `bridge_curve` | Curva del dorso | 0.9–1.1 |
| Nariz | `bridge_height` | Altura del puente | 0.9–1.1 |
| Nariz | `tip_width` | Ancho de punta nasal | 0.9–1.1 |
| Nariz | `tip_depth` | Proyección de punta nasal | 0.9–1.1 |
| Nariz | `tip_pitch` | Elevación de punta nasal | 0.9–1.1 |
| Nariz | `nostril_width` | Ancho de narinas | 0.9–1.1 |
| Nariz | `nostril_height` | Altura de narinas | 0.9–1.1 |
| Labios | `upper_lip` | Grosor de labio superior | 0.9–1.1 |
| Labios | `lower_lip` | Grosor de labio inferior | 0.9–1.1 |
| Labios | `upper_depth` | Proyección de labio superior | 0.9–1.1 |
| Labios | `lower_depth` | Proyección de labio inferior | 0.9–1.1 |
| Labios | `cupid_bow` | Arco de Cupido | 0.9–1.1 |
| Labios | `philtrum_depth` | Profundidad del surco nasolabial central | 0.9–1.1 |
| Labios | `corner_height` | Elevación de comisuras | 0.9–1.1 |
| Labios | `corner_depth` | Profundidad de comisuras | 0.9–1.1 |
| Orejas | `lobe_length` | Longitud del lóbulo | 0.9–1.1 |
| Orejas | `lobe_width` | Ancho del lóbulo | 0.9–1.1 |
| Orejas | `ear_rotation` | Rotación de oreja | 0.9–1.1 |
| Orejas | `helix_width` | Grosor del borde de la oreja | 0.9–1.1 |
| Contorno | `temple_depth` | Hundimiento de sienes | 0.9–1.1 |
| Contorno | `cheek_hollow` | Depresión bajo pómulos | 0.9–1.1 |
| Contorno | `jaw_angle` | Ángulo mandibular | 0.9–1.1 |
| Contorno | `chin_cleft` | Hendidura de mentón | 0.9–1.1 |
| Contorno | `chin_roundness` | Redondez del mentón | 0.9–1.1 |
| Contorno | `chin_fold` | Profundidad del surco bajo el labio | 0.9–1.1 |

## Mano

Ocho controles más, aparte de los 100 anteriores. Los siete primeros cambian la malla de las manos libres. `joint_laxity` no cambia la malla: escala los rangos articulares de todo el cuerpo: los que recortan las poses de mano ([guía de poses](../skills/hands/references/poses.md)) y los límites del GLB que respetan las animaciones ([skill de articulaciones](../skills/joints/SKILL.md)).

| Zona | Clave JSON | Efecto | Rango |
|---|---|---|---|
| Palma | `palm_width` | Ancho de palma y separación de nudillos | 0.92–1.08 |
| Dedos | `finger_length` | Largo de los cuatro dedos | 0.92–1.08 |
| Dedos | `digit_ratio` | Proporción índice/anular (2D:4D); alarga uno y acorta el otro | 0.92–1.04 |
| Dedos | `thumb_length` | Largo del pulgar | 0.92–1.08 |
| Dedos | `finger_girth` | Grosor de dedos | 0.9–1.1 |
| Dedos | `knuckle_size` | Volumen de nudillos | 0.9–1.1 |
| Uñas | `nail_length` | Largo libre de la uña | 0.9–1.2 |
| Articulaciones | `joint_laxity` | Escala de los rangos articulares de todo el cuerpo | 0.85–1.15 |
