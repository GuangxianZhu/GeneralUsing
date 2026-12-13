"""正式模型已接管全部定位。仅为未接入的新类型提供占位。"""
import villa_plan as vp
import villa_soft


def build_all(B):
    filled = {o.name.split('_')[0] for o in villa_soft.soft_objects()}
    for anchor in vp.SOFT_ANCHORS:
        aid, level, kind, x, y, X, Y, facing, room = anchor
        if aid in filled:
            continue
        z = villa_soft.mount_z(anchor)
        B.box('Placeholders', 'fabric', x, y, z, X, Y, z + vp.SOFT_KINDS[kind][1])
