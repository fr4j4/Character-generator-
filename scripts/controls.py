"""Single registry for JSON, CLI, validation and user-facing discovery."""
from typing import NamedTuple


class Control(NamedTuple):
    level: str
    region: str
    label: str
    low: float
    high: float
    default: float = 1.
    affects_mesh: bool = True


CONTROLS = {
    'height': Control('Cuerpo', 'General', 'Estatura', 145, 210, 181),
    'build': Control('Cuerpo', 'General', 'Contextura', 0.85, 1.17),
    'adiposity': Control('Cuerpo', 'General', 'Volumen de tejido adiposo', 0.9, 1.1),
    'muscle': Control('Cuerpo', 'General', 'Desarrollo muscular', 0.9, 1.1),
    'head_scale': Control('Cuerpo', 'Cabeza y cuello', 'Tamaño global de la cabeza', 0.94, 1.06),
    'head_breadth': Control('Cuerpo', 'Cabeza y cuello', 'Ancho del cráneo', 0.94, 1.06),
    'neck_width': Control('Cuerpo', 'Cabeza y cuello', 'Ancho del cuello', 0.9, 1.1),
    'neck_depth': Control('Cuerpo', 'Cabeza y cuello', 'Profundidad del cuello', 0.9, 1.1),
    'shoulders': Control('Cuerpo', 'Brazos', 'Separación de hombros', 0.88, 1.12),
    'shoulder_slope': Control('Cuerpo', 'Brazos', 'Inclinación de hombros', 0.9, 1.1),
    'upper_arm': Control('Cuerpo', 'Brazos', 'Grosor del brazo', 0.88, 1.12),
    'forearm': Control('Cuerpo', 'Brazos', 'Grosor del antebrazo', 0.88, 1.12),
    'hand_size': Control('Cuerpo', 'Brazos', 'Tamaño de mano', 0.92, 1.08),
    'chest_width': Control('Cuerpo', 'Torso', 'Ancho del tórax', 0.9, 1.1),
    'chest_depth': Control('Cuerpo', 'Torso', 'Proyección del pecho', 0.9, 1.1),
    'chest_height': Control('Cuerpo', 'Torso', 'Altura del pecho', 0.9, 1.1),
    'back_curve': Control('Cuerpo', 'Torso', 'Curvatura de la espalda', 0.9, 1.1),
    'waist': Control('Cuerpo', 'Torso', 'Ancho de cintura', 0.88, 1.12),
    'abdomen': Control('Cuerpo', 'Torso', 'Proyección del abdomen', 0.88, 1.12),
    'hips': Control('Cuerpo', 'Tren inferior', 'Separación de caderas', 0.88, 1.12),
    'seat': Control('Cuerpo', 'Tren inferior', 'Proyección de glúteos', 0.9, 1.1),
    'thighs': Control('Cuerpo', 'Tren inferior', 'Volumen de muslos', 0.88, 1.12),
    'calves': Control('Cuerpo', 'Tren inferior', 'Volumen de pantorrillas', 0.88, 1.12),
    'foot_size': Control('Cuerpo', 'Tren inferior', 'Tamaño del pie', 0.92, 1.08),
    'face': Control('Rostro', 'Contorno', 'Ancho general del rostro', 0.9, 1.1),
    'face_height': Control('Rostro', 'Contorno', 'Altura del rostro', 0.9, 1.1),
    'profile': Control('Rostro', 'Contorno', 'Convexidad del perfil', 0.9, 1.1),
    'forehead_height': Control('Rostro', 'Contorno', 'Altura frontal', 0.9, 1.1),
    'forehead_slope': Control('Rostro', 'Contorno', 'Inclinación de frente', 0.9, 1.1),
    'eye_spacing': Control('Rostro', 'Ojos', 'Separación de ojos', 0.94, 1.06),
    'eye_size': Control('Rostro', 'Ojos', 'Tamaño ocular', 0.9, 1.1),
    'eye_height': Control('Rostro', 'Ojos', 'Posición vertical de ojos', 0.9, 1.1),
    'eye_depth': Control('Rostro', 'Ojos', 'Profundidad ocular', 0.9, 1.1),
    'eye_tilt': Control('Rostro', 'Ojos', 'Inclinación de ojos', 0.9, 1.1),
    'brow_height': Control('Rostro', 'Cejas', 'Altura de cejas', 0.9, 1.1),
    'brow_span': Control('Rostro', 'Cejas', 'Longitud de cejas', 0.9, 1.1),
    'brow_spacing': Control('Rostro', 'Cejas', 'Separación de cejas', 0.9, 1.1),
    'brow_arch': Control('Rostro', 'Cejas', 'Arco de cejas', 0.9, 1.1),
    'ear_size': Control('Rostro', 'Orejas', 'Tamaño de oreja', 0.9, 1.1),
    'ear_height': Control('Rostro', 'Orejas', 'Posición vertical de oreja', 0.9, 1.1),
    'ear_flare': Control('Rostro', 'Orejas', 'Separación del cráneo', 0.9, 1.1),
    'cheeks': Control('Rostro', 'Mejillas', 'Volumen de mejillas', 0.94, 1.06),
    'cheek_height': Control('Rostro', 'Mejillas', 'Altura de mejillas', 0.9, 1.1),
    'malar_width': Control('Rostro', 'Mejillas', 'Ancho de pómulos', 0.9, 1.1),
    'malar_height': Control('Rostro', 'Mejillas', 'Altura de pómulos', 0.9, 1.1),
    'malar_depth': Control('Rostro', 'Mejillas', 'Proyección de pómulos', 0.9, 1.1),
    'nose': Control('Rostro', 'Nariz', 'Proyección nasal', 0.8, 1.2),
    'nose_width': Control('Rostro', 'Nariz', 'Ancho nasal', 0.9, 1.1),
    'nose_height': Control('Rostro', 'Nariz', 'Posición vertical nasal', 0.9, 1.1),
    'nose_pitch': Control('Rostro', 'Nariz', 'Rotación nasal', 0.9, 1.1),
    'mouth': Control('Rostro', 'Boca', 'Ancho de boca', 0.9, 1.1),
    'mouth_height': Control('Rostro', 'Boca', 'Posición vertical de boca', 0.9, 1.1),
    'mouth_depth': Control('Rostro', 'Boca', 'Proyección de boca', 0.9, 1.1),
    'mouth_tilt': Control('Rostro', 'Boca', 'Inclinación de la línea de labios', 0.9, 1.1),
    'jaw': Control('Rostro', 'Mandíbula', 'Ancho mandibular', 0.87, 1.12),
    'jaw_height': Control('Rostro', 'Mandíbula', 'Altura de ángulo mandibular', 0.9, 1.1),
    'jaw_depth': Control('Rostro', 'Mandíbula', 'Proyección mandibular', 0.9, 1.1),
    'chin_width': Control('Rostro', 'Mandíbula', 'Ancho de mentón', 0.9, 1.1),
    'chin_height': Control('Rostro', 'Mandíbula', 'Altura de mentón', 0.9, 1.1),
    'chin_depth': Control('Rostro', 'Mandíbula', 'Proyección de mentón', 0.9, 1.1),
    'iris_size': Control('Detalle', 'Ojos', 'Diámetro de iris', 0.9, 1.1),
    'pupil_size': Control('Detalle', 'Ojos', 'Diámetro de pupila', 0.9, 1.1),
    'upper_lid': Control('Detalle', 'Ojos', 'Curvatura del párpado superior', 0.9, 1.1),
    'lower_lid': Control('Detalle', 'Ojos', 'Curvatura del párpado inferior', 0.9, 1.1),
    'lid_crease': Control('Detalle', 'Ojos', 'Altura del pliegue palpebral', 0.9, 1.1),
    'eye_inner': Control('Detalle', 'Ojos', 'Altura del lagrimal', 0.9, 1.1),
    'eye_outer': Control('Detalle', 'Ojos', 'Altura del canto externo', 0.9, 1.1),
    'lash_length': Control('Detalle', 'Ojos', 'Longitud de pestañas', 0.9, 1.1),
    'brow_thickness': Control('Detalle', 'Cejas', 'Grosor de cejas', 0.9, 1.1),
    'brow_tail': Control('Detalle', 'Cejas', 'Altura de la cola', 0.9, 1.1),
    'brow_peak': Control('Detalle', 'Cejas', 'Ubicación del arco', 0.9, 1.1),
    'brow_ridge': Control('Detalle', 'Cejas', 'Proyección del arco superciliar', 0.9, 1.1),
    'root_width': Control('Detalle', 'Nariz', 'Ancho de raíz nasal', 0.9, 1.1),
    'root_depth': Control('Detalle', 'Nariz', 'Profundidad de raíz nasal', 0.9, 1.1),
    'bridge_width': Control('Detalle', 'Nariz', 'Ancho de puente', 0.9, 1.1),
    'bridge_curve': Control('Detalle', 'Nariz', 'Curva del dorso', 0.9, 1.1),
    'bridge_height': Control('Detalle', 'Nariz', 'Altura del puente', 0.9, 1.1),
    'tip_width': Control('Detalle', 'Nariz', 'Ancho de punta nasal', 0.9, 1.1),
    'tip_depth': Control('Detalle', 'Nariz', 'Proyección de punta nasal', 0.9, 1.1),
    'tip_pitch': Control('Detalle', 'Nariz', 'Elevación de punta nasal', 0.9, 1.1),
    'nostril_width': Control('Detalle', 'Nariz', 'Ancho de narinas', 0.9, 1.1),
    'nostril_height': Control('Detalle', 'Nariz', 'Altura de narinas', 0.9, 1.1),
    'upper_lip': Control('Detalle', 'Labios', 'Grosor de labio superior', 0.9, 1.1),
    'lower_lip': Control('Detalle', 'Labios', 'Grosor de labio inferior', 0.9, 1.1),
    'upper_depth': Control('Detalle', 'Labios', 'Proyección de labio superior', 0.9, 1.1),
    'lower_depth': Control('Detalle', 'Labios', 'Proyección de labio inferior', 0.9, 1.1),
    'cupid_bow': Control('Detalle', 'Labios', 'Arco de Cupido', 0.9, 1.1),
    'philtrum_depth': Control('Detalle', 'Labios', 'Profundidad del surco nasolabial central', 0.9, 1.1),
    'corner_height': Control('Detalle', 'Labios', 'Elevación de comisuras', 0.9, 1.1),
    'corner_depth': Control('Detalle', 'Labios', 'Profundidad de comisuras', 0.9, 1.1),
    'lobe_length': Control('Detalle', 'Orejas', 'Longitud del lóbulo', 0.9, 1.1),
    'lobe_width': Control('Detalle', 'Orejas', 'Ancho del lóbulo', 0.9, 1.1),
    'ear_rotation': Control('Detalle', 'Orejas', 'Rotación de oreja', 0.9, 1.1),
    'helix_width': Control('Detalle', 'Orejas', 'Grosor del borde de la oreja', 0.9, 1.1),
    'temple_depth': Control('Detalle', 'Contorno', 'Hundimiento de sienes', 0.9, 1.1),
    'cheek_hollow': Control('Detalle', 'Contorno', 'Depresión bajo pómulos', 0.9, 1.1),
    'jaw_angle': Control('Detalle', 'Contorno', 'Ángulo mandibular', 0.9, 1.1),
    'chin_cleft': Control('Detalle', 'Contorno', 'Hendidura de mentón', 0.9, 1.1),
    'chin_roundness': Control('Detalle', 'Contorno', 'Redondez del mentón', 0.9, 1.1),
    'chin_fold': Control('Detalle', 'Contorno', 'Profundidad del surco bajo el labio', 0.9, 1.1),
    'palm_width': Control('Mano', 'Palma', 'Ancho de palma y separación de nudillos', 0.92, 1.08),
    'finger_length': Control('Mano', 'Dedos', 'Largo de los cuatro dedos', 0.92, 1.08),
    'digit_ratio': Control('Mano', 'Dedos', 'Proporción índice/anular (2D:4D)', 0.92, 1.04),
    'thumb_length': Control('Mano', 'Dedos', 'Largo del pulgar', 0.92, 1.08),
    'finger_girth': Control('Mano', 'Dedos', 'Grosor de dedos', 0.9, 1.1),
    'knuckle_size': Control('Mano', 'Dedos', 'Volumen de nudillos', 0.9, 1.1),
    'nail_length': Control('Mano', 'Uñas', 'Largo libre de la uña', 0.9, 1.2),
    'joint_laxity': Control('Mano', 'Articulaciones', 'Escala de los rangos articulares de todo el cuerpo', 0.85, 1.15,
                            affects_mesh=False),
}


def validate(config):
    for key, control in CONTROLS.items():
        value = config[key]
        if (type(value) not in (int, float) or (key == 'height' and type(value) is not int)
                or not control.low <= value <= control.high):
            raise ValueError(f'{key} requiere un valor de {control.low} a {control.high}')


def describe():
    for key, c in CONTROLS.items():
        flag = '--' + key.replace('_', '-')
        print(f'{c.level:8} {flag:20} {c.low}–{c.high}  {c.label}')
