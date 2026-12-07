
import maya.cmds as cmds
from maya import cmds, OpenMaya
import math
import maya.api.OpenMaya as om
import maya.OpenMayaAnim as oma
import importlib
import os
import re
import numpy as np
from numpy import matrix as nMatrix
from contextlib import contextmanager
try:
    from PySide6.QtCore import QSignalBlocker
except ModuleNotFoundError:
    from PySide2.QtCore import QSignalBlocker

from systems import (
    OPM
)
from utils import (
    utils_os
)

importlib.reload(utils_os)
importlib.reload(OPM)


def progress_value(step, total_steps):
    pv = (step + 1) * 100 / total_steps
    return pv

#----------------------------- HIERARCHY --------------------------------------

def parent_object_list(ls):
    ls.reverse()

    for i in range(len(ls)):
        if ls[i] == ls[-1]:
            continue
        cmds.parent(ls[i], ls[i+1])
    # return the given list back top its original order.
    ls.reverse()


#------------------------------- ANIM -----------------------------------------

def keyframeSelectedControls(startFrame=0, endFrame=400, interval=10):
    """
    Set keyframes on selected controls every N frames in a range.
    
    Args:
        startFrame (int): Start frame of range
        endFrame (int): End frame of range
        interval (int): Frame interval between keys
    """
    selection = cmds.ls(selection=True, type="transform")
    
    if not selection:
        cmds.warning("No controls selected.")
        return
    
    for frame in range(startFrame, endFrame + 1, interval):
        cmds.currentTime(frame)
        for control in selection:
            cmds.setKeyframe(control, attribute=["tx", "ty", "tz"])
            cmds.setKeyframe(control, attribute=["rx", "ry", "rz"])
            cmds.setKeyframe(control, attribute=["sx", "sy", "sz"])
    
    print(f"Keyframed {len(selection)} controls from frame {startFrame} to {endFrame} every {interval} frames.")
# keyframeSelectedControls(startFrame=0, endFrame=400, interval=10)

#---------------------------- CONNECTIONS -------------------------------------
def cr_node_if_not_exists(util_type, node_type, node_name, set_attrs=None):
    # This dict swaps the attribute the BM is using to support maya 2022!
    blend_matrix_attr_dict = {
        "translateWeight":"useTranslate", 
        "rotateWeight":"useRotate",
        "scaleWeight":"useScale",
        "shearWeight":"useShear"
        }
    if not cmds.objExists(node_name):
        if util_type:
            cmds.shadingNode(node_type, au=1, n=node_name)
        else:
            cmds.createNode(node_type, n=node_name)
        if set_attrs:
            for attr, value in set_attrs.items():
                try:
                    cmds.setAttr(f"{node_name}.{attr}", value)
                except RuntimeError:
                    bm_split = attr.split(".") # `target[0].useScale`
                    print(f"Set the attribute with: {bm_split[0]}.{blend_matrix_attr_dict[bm_split[-1]]}")
                    swapped_bm_atr = f"{bm_split[0]}.{blend_matrix_attr_dict[bm_split[-1]]}"
                    cmds.setAttr(f"{node_name}.{swapped_bm_atr}", value)
                                             
                                
def connect_attr(source_attr, target_attr):
    connections = cmds.listConnections(target_attr, destination=False ,source=True)
    #print(f"here is the listed connection: {connections}")
    if not connections:
        cmds.connectAttr(source_attr, target_attr, force=True)
    else:
        print(f" CON {source_attr} is already connected to {target_attr} ")


class Plg():
    axis = ['X', 'Y', 'Z']
    mtx_ins = []
    inp_axis = []
    out_axis = []
    for x in range(3):
        mtx_ins.append(f".matrixIn[{x}]")
        inp_axis.append(f".input{axis[x]}")
        out_axis.append(f".output{axis[x]}")
    
    inMatrixs = []
    for x in range(3):
        # print(f"ORI: inMatrixs == `{inMatrixs}`")
        # if x == 0:
        #     x = 1 
        # elif x == 1:
        #     x = 2
        inMatrixs.append(f".inMatrix{x}")

    input1_val = []   
    input2_val = []
    for x in range(3):
        input1_val.append(f".input1{axis[x]}")
        input2_val.append(f".input2{axis[x]}")
    

    target_mtx = []
    for x in range(5):
        target_mtx.append(f".target[{x}].targetMatrix")

    color1_plg = []
    color2_plg = []
    color3_plg = []
    out_color_plg = []
    out_letter = []
    for x in ["R", "G", "B"]:
        color1_plg.append(f".color1{x}")
        color2_plg.append(f".color2{x}")
        color3_plg.append(f".color3{x}")
        out_color_plg.append(f".outColor{x}")
        out_letter.append(f".output{x}")

    output_plg = ".output"
    inputT_plug = ".inputTranslate"
    inputR_plug = ".inputRotate"
    outT_plug = ".outputTranslate"
    outR_plug = ".outputRotate"
    mtx_sum_plg = ".matrixSum"
    wld_mtx_plg = ".worldMatrix[0]"
    wld_inv_mtx_plg = ".worldInverseMatrix[0]"
    wld_space_plg = ".worldSpace[0]"
    wld_up_mtx_plg = ".worldUpMatrix"
    inp_mtx_plg = ".inputMatrix"
    out_mtx_plg = ".outputMatrix"
    opm_plg = ".offsetParentMatrix"
    prt_plg = ".parentMatrix[0]"
    flt_A = ".floatA"
    flt_B = ".floatB"
    out_flt = ".outFloat"
    arc_len_plg = ".arcLength"
    inp_curve_plg = ".inputCurve"
    blndr_plg = ".blender"
    geopath_plg = ".geometryPath"
    cmpM_ac_plg = ".allCoordinates"
    rot_plg = ".rotate"
    u_plg = ".uValue"
    distance_plg = ".distance"
    vis_plg = ".visibility"
    inMtx_plg = ".inMatrix"
    ovrride_plg = ".overrideEnabled"
    dispTyp_plg = ".overrideDisplayType"


def check_non_default_transforms(obj):
    attributes = ['translate', 'rotate', 'scale']
    # check for translate & rotate vals with 0 & scale with 1
    for atr in attributes:
        values = cmds.getAttr(f"{obj}.{atr}")[0]
        if any(value != 0 for value in values) if atr != 'scale' else any(value != 1 for value in values):
            return True
    return False

#----------------------------- ATTRIBUTES -------------------------------------
def add_attr_if_not_exists(node_name, attr_name, attr_type, visible=True):
    if cmds.objExists(node_name):
        if not cmds.attributeQuery(attr_name, node=node_name, exists=True):
            if attr_type == 'matrix':
                cmds.addAttr(node_name, longName=attr_name, attributeType=attr_type)
            else:
                cmds.addAttr(node_name, longName=attr_name, attributeType=attr_type, defaultValue=0)
            if visible:
                cmds.setAttr(f"{node_name}.{attr_name}", lock=False, keyable=True, 
                                channelBox=True
                            )
            else:
                cmds.setAttr(f"{node_name}.{attr_name}", lock=False, keyable=False, 
                                channelBox=False
                            )
    else:
        print(f"Node '{node_name}' does not exist.")


def add_locked_attrib(ctrl, en):              
    dividerNN = " " 
    atrrType = "enum"
    
    for attr in en:
        # Generate the long name for the attribute
        ln = f"{attr.lower()}_dvdr"
        attr.upper() 

        #check if the attribute already exists
        if not cmds.attributeQuery(ln, node=ctrl, exists=True):
            try:
                # add the attributes
                cmds.addAttr(ctrl, longName=ln, niceName=dividerNN, 
                            attributeType=atrrType, enumName=attr, k=True
                            )
                
                cmds.setAttr(f"{ctrl}.{ln}", lock=True, keyable=False, 
                            channelBox=True
                            )
                print(f"Added locked attr {attr} on {ctrl}")
            except Exception as e:
                print(f"Failed to add locked attr {attr} on {ctrl}: {e}")
        else:
            print(f"Attribute {attr} already exists on {ctrl}")


def add_float_attrib(ctrl, flt, val, limited):
    MinVal = val[0]
    MaxVal = val[1]
    
    for target in [ctrl]:
        for attr in flt:
            if not cmds.attributeQuery(attr, node=target, exists=True):
                if limited:                            
                    cmds.addAttr(target, longName=attr, at='double', dv=MinVal, 
                                min= MinVal, max = MaxVal)
                    cmds.setAttr(f"{target}.{attr}", e=1, k=1 )
                else:
                    cmds.addAttr(target, longName=attr, at='double', dv=0, 
                                )
                    cmds.setAttr(f"{target}.{attr}", e=1, k=1 )
            else:
                print(f"Attribute {attr} already exists on {target}")


def proxy_attr_list(master_ctrl, ctrl_list, N_of_Attr):
    ctrls = cmds.ls(sl=1, type="transform")

    for target in [ctrl_list]:
        cmds.addAttr( target, ln=N_of_Attr, proxy=f"{master_ctrl}.{N_of_Attr}" )


def custom_enum_attr(ctrl, enm_lng_nm, CtrlEnmOptions):
    print("In util the control is: ", ctrl)
    print("In util the attr is: ", enm_lng_nm)
    for target in [ctrl]:
        if not cmds.attributeQuery(enm_lng_nm, node=target, exists=True):
            cmds.addAttr(target, longName=enm_lng_nm, at="enum", enumName=CtrlEnmOptions )
            print(f"{target}.{enm_lng_nm}")
            cmds.setAttr( f"{target}.{enm_lng_nm}", e=1, k=1 )
    #custom_enum_attr( "James", "Thuki:Arron:Harv")

#---------------------------------- CTRL --------------------------------------
def colour_ctrls(ctrl_name_list, side):
    for x in range(len(ctrl_name_list)):
        cmds.setAttr(f"{ctrl_name_list[x]}.overrideEnabled", 1)
        if side == "L":
            cmds.setAttr(f"{ctrl_name_list[x]}.overrideColor", 13)
        elif side == "R":
            cmds.setAttr(f"{ctrl_name_list[x]}.overrideColor", 6)
        elif side == "M":
            cmds.setAttr(f"{ctrl_name_list[x]}.overrideColor", 17)


def get_last_two_items_of_name(name):
    parts_list = name.split('_')[1:]
    result = '_'.join(parts_list)
    return result


def replace_ctrl_list(curve_list):
    # curve_list = cmds.ls(sl=1)
    print(curve_list)
    shapes = [cmds.listRelatives(crv, type="nurbsCurve", c=1) for crv in curve_list]
    shape_grp = [cmds.listRelatives(shape, p=1)[0] for shape in shapes]
    cmds.parent(shapes[:1][0], shape_grp[1:], s=1, r=1)
    cmds.delete( shape_grp[0], shapes[1:][0] )
    cmds.select(cl=1)


def replace_control(new_ctrl, replace_ctrl, colour, scale=None):
            imp_dir = os.path.join(
                utils_os.create_directory(
                    "Jmvs_tool_box", "imports" ), f"{new_ctrl}.abc")
            imp = cmds.file(imp_dir, i=1, ns="temp_name", rnn=1)[0]
            if scale:
                cmds.scale(scale, scale, scale, imp, r=1)
                cmds.makeIdentity(imp, a=1, t=0, r=0, s=1, n=0, pn=1)
            replace_ctrl_list([imp, replace_ctrl])
            cmds.setAttr(f"{replace_ctrl}.overrideEnabled", 1)
            cmds.setAttr(f"{replace_ctrl}.overrideColor", colour)


# Open Uniform Knot vector function
def get_open_uniform_kv(n, d): # n = num of cv & d = degree
    '''
    # Examples: # Maximum value of 'd' is 1 less than 'n'
        core.get_open_uniform_kv(4,1)
        core.get_open_uniform_kv(4,2) 
        core.get_open_uniform_kv(4,3)

    # Attributes:
        n (int): num of control vertices
        d (int): degree of outputs
    '''
    # contatonate list's together by edding them
    # formula = [d+1 Zeroes] + [fraction] + [d+1 Ones]
    return [0] * (d + 1) + [(i - d) / (n - d) for i in range(d + 1, n)] + [1] * (d + 1)
    

def get_periodic_uniform_kv(n, d): # Assume this is ALWAYS closed curve!
    '''
    # Get periodic uniform knot vector. Append 'd' values to the start and end for closed curve!

    # Examples:
        core.get_periodic_uniform_kv(4, 2)

    # Attributes:
        n (int): num of control vertices
        d (int): degree of outputs
    '''
    # define step value
    i = 1.0 / (n + d)
    # define values at start. Must go backwards to determine this. 
    return [-i * a for a in range(d, 0, -1)] + [i * a for a in range(n + d + 1)] + [i * a + 1 for a in range(1, d + 1)]


def knot_vector(kv_type, cvs, d):
    '''
    # Example: 
        core.knot_vector(False, ['a', 'b', 'c', 'd'], 2)
        core.knot_vector(True, ['a', 'b', 'c', 'd'], 1)

    # Attributes:
        kv_type (bool): True == 'periodic' | False == 'open'
        cvs (list): cvs, usually the joints
        d (int): degree of outputs
    '''
    # copy of cvs
    cvs_copy = cvs[:]
    print(kv_type, cvs, d)

    if kv_type == False:
        print("OPEN:", len(cvs), d)
        # kv = get_open_uniform_kv(len(cvs), d)
        kv = ""
    elif kv_type == True:
        kv = get_periodic_uniform_kv(len(cvs), d)
        # insert values into start & end for closed kv
        for i in range(d):
            # inserts last items to start of list
            cvs_copy.insert(0, cvs[len(cvs)-i-1])
            # append first items to end of the list
            cvs_copy.append(cvs[i])
    return kv, cvs_copy


def record_ctrl_data(control):
    degree = cmds.getAttr(f"{control}.degree")

    if isinstance(degree, list):
        degree = degree[0]
    form = cmds.getAttr(f"{control}.form")
    if isinstance(form, list):
        form = form[0]
    periodic = True if form == 3 else False
    
    cvs = cmds.getAttr(f"{control}.controlPoints[*]")
    cvs = [(cv[0], cv[1], cv[2]) for cv in cvs]
    
    kv = knot_vector(periodic, cvs, degree)
    scale = cmds.xform(control, q=1, s=1, worldSpace=1) 
    colour = cmds.getAttr(f"{control}.overrideColor")
    
    adjust_attr = "Adjust_Pos"
    result = cmds.attributeQuery("Adjust_Pos", node=control, exists=True)
    if result:
        adjust_val = cmds.getAttr(f"{control}.{adjust_attr}")
        data = {"degree": degree, "periodic": periodic, 
        "points": cvs, "knot": kv, "scale": scale, "colour":colour, "adjust_attr":adjust_val
        }
    else:
        data = {"degree": degree, "periodic": periodic, 
        "points": cvs, "knot": kv, "scale": scale, "colour":colour
        }

    return data


def rebuild_ctrl(control, curve_info_dict):
    try:
        cmds.setAttr(f"{control}.degree", curve_info_dict["degree"])
        if curve_info_dict["periodic"]:
            cmds.closeCurve(control, preserveShape=True)
        for i, cv in enumerate(curve_info_dict["points"]):
            cmds.setAttr(f"{control}.controlPoints[{i}]", cv[0], cv[1], cv[2])
        cmds.rebuildCurve(control, degree=curve_info_dict["degree"], keepRange=0, keepControlPoints=True)
        
        cmds.xform(control, s=curve_info_dict["scale"], worldSpace=1) 
        
        cmds.setAttr(f"{control}.overrideColor", curve_info_dict["colour"])
        
        print(f"AAAAAAA > control anem = {control}, scale = {curve_info_dict['scale']}")

        adjust_attr = "Adjust_Pos"
        result = cmds.attributeQuery("Adjust_Pos", node=control, exists=True)
        if result:
            cmds.setAttr(f"{control}.{adjust_attr}", curve_info_dict["adjust_attr"])
    except Exception as e:
        pass
        # print(f"Issue with rebuilding control `{control}` with `{curve_info_dict}`:{e}")


def get_motionpath_u_value(moPath_list):
    u_val = []
    for mop in moPath_list:
        u_val.append(cmds.getAttr(f"{mop}{Plg.u_plg}"))


def cr_straight_cubic_curve(crv_name, start_pos, end_pos, degree=3):
    '''
    # Description:
        Creates a perfectly straight 3-degrees curve between two positions 
        by evenly spacing the intermediate control verts.
    # Attributes:
        start_pos (tuple): The (x, y, z) coordinates for the curve's start point.
        end_pos (tuple): The (x, y, z) coordinates for the curve's end point.
    # Returns:
        logic_curve (string): The logic curve created. 
    '''
    # Convert pos to MVector objects for vector math
    start_vec = om.MVector(start_pos)
    end_vec = om.MVector(end_pos)
    
    # Calculate the vector from the start to the end position
    direction_vec = end_vec - start_vec

    # A degree 3 curve has 4 CVs. To space them evenly, calculate the position
    # at 1/3 and 2/3 of the way along the line.
    # Position for the second CV (one third of the way)
    pos2 = start_vec + (direction_vec * (1.0 / 3.0))
    # Position for the third CV (two thirds of the way)
    pos3 = start_vec + (direction_vec * (2.0 / 3.0))
    # The list of CVs for the curve command.
    curve_points = [
        start_pos,
        (pos2.x, pos2.y, pos2.z),
        (pos3.x, pos3.y, pos3.z),
        end_pos
    ]
    # Create the curve using the cmds.curve command.
    curve = cmds.curve(n=crv_name, d=degree, p=curve_points)
    
    return curve, [list(curve_points[1]), list(curve_points[2])]


#--------------------------------- HIERARCHY ----------------------------------
def cr_empty_grp(group_name):
    if not cmds.objExists(group_name):
        cr_node_if_not_exists(0, "transform", group_name)


def ofst_grp_to_zero(item, grp_name):
    cr_empty_grp(grp_name)
    cmds.matchTransform(grp_name, item)
    cmds.parent(item, grp_name)
    cmds.select(cl=1)


def get_first_child(group_name):
    children = cmds.listRelatives(group_name, children=True)
    if children:
        return children[0]
    else:
        return None


def get_name_id_data_from_component(component_sel):
    if 'mdl_' in component_sel:
        split_names = component_sel.split('_')[1:]
    else:
        split_names = component_sel.split('_')
    module_name = split_names[0]
    unique_id = split_names[1]
    side = split_names[2]

    return module_name, unique_id, side


def make_group_and_parent(grp_name, parent):
    cr_empty_grp(grp_name)
    cmds.parent(grp_name, parent)


def group_module(module_name, unique_id, side, input_grp, output_grp, ctrl_grp=None, joint_grp=None, logic_grp=None):
        grp_module_name = f"grp_mdl_{module_name}_{unique_id}_{side}"
        if not cmds.objExists(grp_module_name):
            cmds.group(n=grp_module_name, em=1)
        
        if cmds.objExists(input_grp) and cmds.objExists(output_grp):
            cmds.parent(input_grp, output_grp, grp_module_name)

        # check if the ctrl grp name provided exists in the scene!
        if ctrl_grp:
            if cmds.objExists(ctrl_grp):
                try:
                    cmds.parent(ctrl_grp, grp_module_name)
                except Warning:
                    pass
            else:
                print(f"No module child group `{ctrl_grp}` exists in the scene")

        if joint_grp:
            if cmds.objExists(joint_grp):
                cmds.parent(joint_grp, grp_module_name)
            else:
                print(f"No module child group `{joint_grp}` exists in the scene")

        if logic_grp:
            if cmds.objExists(logic_grp):
                cmds.parent(logic_grp, grp_module_name)
                cmds.hide(logic_grp)
            else:
                print(f"No module child group `{logic_grp}` exists in the scene")
        cmds.select(cl=1)
        print(F"Grouped Module: {module_name}_{unique_id}_{side}")


# ------------------------------- GET DATA ------------------------------------
def get_object_shape(obj):
    # `noIntermediate` along with `shapes` ignores other itermediate shape nodes.  
    object_shape = cmds.listRelatives(obj, shapes=True, noIntermediate=True)[0] 
    return object_shape


def get_pv_pos_rot(top_obj, pv_obj, end_obj):
        # start = cmds.xform(top_obj, q=1,ws=1,t=1)
        # mid = cmds.xform(pv_obj, q=1,ws=1,t=1)
        # end = cmds.xform(end_obj, q=1,ws=1,t=1)

        startV = OpenMaya.MVector(top_obj[0], top_obj[1], top_obj[2])
        midV = OpenMaya.MVector(pv_obj[0], pv_obj[1], pv_obj[2])
        endV = OpenMaya.MVector(end_obj[0], end_obj[1], end_obj[2])

        startEnd = endV - startV
        startMid = midV - startV

        dotP = startMid * startEnd

        proj = float(dotP) / float(startEnd.length())

        startEndN = startEnd.normal()

        projV = startEndN * proj
        arrowV = startMid - projV
        finalV = arrowV + midV

        cross1= startEnd ^ startMid
        cross1.normalize()

        cross2 = cross1 ^ arrowV
        cross2.normalize()
        arrowV.normalize()

        matrixV = [arrowV.x, arrowV.y, arrowV.z, 0,
                cross1.x, cross1.y, cross1.z, 0,
                cross2.x, cross2.y, cross2.z, 0,
                0,0,0,1]
                
        matrixM = OpenMaya.MMatrix()
        OpenMaya.MScriptUtil.createMatrixFromList(matrixV, matrixM)

        matrixFn = OpenMaya.MTransformationMatrix(matrixM)

        rot = matrixFn.eulerRotation()

        pv_pos = [finalV.x, finalV.y, finalV.z]
        pv_rot = [(rot.x/math.pi*180.0), (rot.y/math.pi*180.0), (rot.z/math.pi*180.0)]

        return pv_pos, pv_rot

# create_pole_vector("jnt_rig_bipedArm_shoulder_0_L", "jnt_rig_bipedArm_elbow_0_L", "jnt_rig_bipedArm_wrist_0_L")


def get_selection_trans_rots_dictionary():
    selection = cmds.ls(sl=1, type="transform")
    
    translation_pos = {}
    rotation_pos = {}
    
    for sel in selection:
        trans_ls = cmds.xform(sel, q=True, t=True, ws=True)
        rot_ls = cmds.xform(sel, q=True, ro=True, ws=True)
        
        translation_pos[sel] = trans_ls
        rotation_pos[sel] = rot_ls
        
    print("Trans_dictionary = ", translation_pos)
    print("Rots_dictionary = ", rotation_pos)

    return translation_pos, rotation_pos


def round_to_even(num: float) -> int:
    # Standard rounding to nearest integer
    rounded = round(num)
    
    # If it's already even, return it
    if rounded % 2 == 0:
        return rounded
    
    # If not, adjust toward the closer even
    lower = rounded - 1
    upper = rounded + 1
    
    # In the rare case: exactly halfway -> go up to even num. 
    if abs(num - rounded) == 0.5:
        return upper

    # Pick whichever is closer to the original number
    if abs(num - lower) <= abs(num - upper):
        return lower
    else:
        return upper


def mtrans_and_pivot_to_origin(target_obj, source_obj, translation_vector=None, rotate=None):
    cmds.matchTransform(target_obj, source_obj)
    if rotate:
        for key, value in rotate.items():
            cmds.rotate(target_obj, )
            cmds.setAttr(f"{target_obj}.rotate{key}", value)
            cmds.makeIdentity(target_obj, a=1, t=0, r=1, s=0, n=0, pn=1)
    if translation_vector:
        cvs = cmds.ls(f"{target_obj}.cv[*]", flatten=True)
        # Move each CV by the specified translation vector
        for cv in cvs:
            cmds.xform(cv, translation=translation_vector, relative=True)
    
    cmds.xform(target_obj, pivots=(0,0,0), ws=True)


def search_geometry_in_scene(custom_uuid_attr):
    '''
    shape_nodes = cmds.ls(dag=1, type='mesh')
    if shape_nodes:
        print(shape_nodes)
        all_geo = []
        for shape in shape_nodes:
            transform = cmds.listRelatives(shape, parent=1, type='transform')[0]
            all_geo.append(transform)
    '''
    objects_with_attr = cmds.ls(f"*.{custom_uuid_attr}", objectsOnly=1)
    all_geo = []
    for obj in objects_with_attr:
        if cmds.objectType(obj) == "transform":
            all_geo.append(obj)

    return all_geo


def get_selected_parent_name(treeView_name, model):
    selection_model = treeView_name.selectionModel()
    selected_indexes = selection_model.selectedIndexes()
    jnt_item = model.itemFromIndex(selected_indexes[0])
    relationship_name = jnt_item.text()
    return relationship_name


def get_first_tree_index(treeView_name):
        selection_model = treeView_name.selectionModel()
        selected_indexes = selection_model.selectedIndexes()

        # is there an item selected?
        if selected_indexes:
            # for the time being get the first selected index (I could change this to handle multiple selections)
            selected_index = selected_indexes[0]
            return selected_index


def find_directory(db_name, root_directory):
            for dirpath, dirnames, filenames in os.walk(root_directory):
                if db_name in filenames:
                    return dirpath
            raise FileNotFoundError(f"Database '{db_name}' not found starting from '{root_directory}'.")


def create_rig_group(name):
    hi_name_list = [name, 'grp_controls', 'grp_geo', 
                'grp_skeleton', 'DO_NOT_TOUCH', 'grp_rig_systems', 
                'grp_blendshapes', 'grp_components', 'grp_misc'
                ]
    def create_group_hierarchy(the_range=range(len(hi_name_list))):
        hi_list = []
        for i in the_range:
            grp = cmds.group(em=1, n=hi_name_list[i])
            hi_list.append(grp)        
        return hi_list
    grp_list = create_group_hierarchy()
    # parent 'grp_controls', 'rig_buffer', 'grp_geo', 'grp_skeleton', 'DO_NOT_TOUCH' to 'JMVS_rig'
    cmds.parent(grp_list[1:5], grp_list[0])
        # parent 'grp_rig_systems', 'grp_blendshapes', 'grp_components', 'grp_misc' to 'DO_NOT_TOUCH'
    cmds.parent(grp_list[5:10], grp_list[4])

    cmds.select(cl=1)


def select_set_displayType(name, checkBox, reference):
        cmds.select(name)
        objects = cmds.ls(sl=1, type="transform")
        if checkBox:
            for obj in objects:
                cmds.setAttr(f"{obj}.overrideEnabled", 1)
                if reference:
                    cmds.setAttr(f"{obj}.overrideDisplayType", 2)
                else:
                    cmds.setAttr(f"{obj}.overrideDisplayType", 1)
        else:
            for obj in objects:
                cmds.setAttr(f"{obj}.overrideEnabled", 1)
                cmds.setAttr(f"{obj}.overrideDisplayType", 0)
        cmds.select(cl=1)


def get_selection_trans_dict(selection, side):    
    translation_pos = {}
    for sel in selection:
        trans_ls = cmds.xform(sel, q=1, translation=1, worldSpace=1)
        if side == 'R':
            trans_ls[0] = -trans_ls[0]
        translation_pos[sel] = list(trans_ls)
    # if the component is on the right side, move it to the exact oposite, which means x is reversed!!
    
    return translation_pos


def get_selection_rot_dict(selection):    
    # rotation_pos = {}
    # for sel in selection:
    #     rot_ls = cmds.xform(sel, q=1, rotation=1, worldSpace=1)
    #     rotation_pos[sel] = list(rot_ls)
    
    rotation_dict = {
        sel:list(cmds.xform(sel, q=1, rotation=1, worldSpace=1))
        for sel in selection
        }

    return rotation_dict


def get_sel_ori_plane_dict(selection, attr_name):    
    geo_plane_attrib = {
        sel:float(cmds.getAttr(f"{sel}.{attr_name}")) 
        for sel in selection
        }

    return geo_plane_attrib


def get_distance(name, start_pos, end_pos):
    # Get distance between the fk controls. 
    temp_start_locator = f"temp_start_pos_{name}"
    temp_end_locator = f"temp_end_pos_{name}"
    cmds.spaceLocator(n=temp_start_locator)
    cmds.spaceLocator(n=temp_end_locator)
    cmds.xform(temp_start_locator, t=start_pos, ws=True)
    cmds.xform(temp_end_locator, t=end_pos, ws=True)

    # cr distance between node & wire the locators!
    db_node = f"DB_temp_distance_{name}"
    cr_node_if_not_exists(1, "distanceBetween", db_node)
    connect_attr(f"{temp_start_locator}{Plg.wld_mtx_plg}", f"{db_node}{Plg.inMatrixs[1]}")
    connect_attr(f"{temp_end_locator}{Plg.wld_mtx_plg}", f"{db_node}{Plg.inMatrixs[2]}")

    distance_value = cmds.getAttr(f"{db_node}.distance")

    cmds.delete(temp_start_locator, temp_end_locator, db_node)

    return distance_value
#------------------------------- DICTIONARY -----------------------------------
# dict2 = {'x': 10, 'y': 20, 'z':30}
def reverse_dict(dictionary):
    keys_list = list(dictionary.keys())[::-1] # reversing values in dict!
    rev_pos_dict = {key: dictionary[key] for key in keys_list}
    print(f"reverse_dict workin on {dictionary}")
    return rev_pos_dict
    # Result: {'z': 30, 'y': 20, 'x': 10}
    
def reverse_values_dict(dict):
    print(f"reverse_values_dict WORKING ")
    key_list = list(dict.keys())
    print(f"keys_list = {key_list}")
    val_list = list(dict.values())[::-1] # reversing values in dict!
    rev_val_dict = {key: val for key, val in zip(key_list, val_list)}
    return rev_val_dict

def reorder_dict_by_key_template(dict_1, dict_2):
        """
        # Description: Reorder 'dict_2' based on the key order of 'dict_1'
        # Arguments:
            dict_1 (dict): Template dictionary defining the desired order.
            dict_2 (dict): Dictionary to be reordered.
        # Returns:
            result_dict (dict) Ordered dict_2 following dict_1's key order
        """
        base_to_full = {}
        dict_1_keys = list(dict_1.keys())
        
        for full_key in dict_2:
            # Find which base key is in this full key.
            for base_key in dict_1_keys:
                if base_key in full_key:
                    base_to_full[base_key] = full_key
                    break
        
        # Build the result_dict in dict_1's order.
        result_dict = {}
        for base_key in dict_1_keys:
            if base_key in base_to_full:
                full_key = base_to_full[base_key]
                result_dict[full_key] = dict_2[full_key]

        return result_dict

def pop_first_item_in_dict(dict):
    new_dict = dict.copy()
    
    # Remove first item from the copy
    if new_dict:
        first_key = next(iter(dict))
        first_value = new_dict.pop(first_key)

    return new_dict
#--------------------------------- COLOUR -------------------------------------
def colour_object(obj, colour):
    cmds.setAttr(f"{obj}.overrideEnabled", 1)
    cmds.setAttr(f"{obj}.overrideColor", colour)


def colour_guide_custom_shape(custom_crv):
    # Firstly, from the 'custom_crv' select all shapes in it & set their overrideEnabled!
    shape_list = cmds.listRelatives(custom_crv, shapes=1)
    for shape in shape_list:
        cmds.setAttr(f"{shape}.overrideEnabled", 1)
        
    # Create lists for shapes with specific patterns in their names!
    yellow_shape = [shape for shape in shape_list if custom_crv in shape]
    for shape in yellow_shape:
        cmds.setAttr(f"{shape}.overrideColor", 22) # 17

    red_shape = [shape for shape in shape_list if "X" in shape]
    for shape in red_shape:
        cmds.setAttr(f"{shape}.overrideColor", 13)

    green_shape = [shape for shape in shape_list if "Y" in shape]
    for shape in green_shape:
        cmds.setAttr(f"{shape}.overrideColor", 14)

    blue_shape = [shape for shape in shape_list if "Z" in shape]
    for shape in blue_shape:
        cmds.setAttr(f"{shape}.overrideColor", 6)

    black_shape = [shape for shape in shape_list if "guidePivot" in shape]
    for shape in black_shape:
        cmds.setAttr(f"{shape}.overrideColor", 1)

    # colour_custom_shape("crv_custom_guide")


def colour_COG_control(custom_crv):
    print(f"Colour_cog = {custom_crv}")
    # Firstly, from the 'custom_crv' select all shapes in it & set their overrideEnabled!
    shape_list = cmds.listRelatives(custom_crv, shapes=1)
    for shape in shape_list:
        cmds.setAttr(f"{shape}.overrideEnabled", 1)
        cmds.setAttr(f"{shape}.overrideColor", 23)
        
    # Create lists for shapes with specific patterns in their names!
    grey_shape = [shape for shape in shape_list if "kite" in shape]
    for shape in grey_shape:
        cmds.setAttr(f"{shape}.overrideColor", 3)
    # colour_COG_control("ctrl_COG")


def colour_root_control(custom_crv):
    
    # Firstly, from the 'custom_crv' select all shapes in it & set their overrideEnabled!
    shape_list = cmds.listRelatives(custom_crv, shapes=1)
    for shape in shape_list:
        cmds.setAttr(f"{shape}.overrideEnabled", 1)
        cmds.setAttr(f"{shape}.overrideColor", 17)
        
    # Create lists for shapes with specific patterns in their names!
    white_shape = [shape for shape in shape_list if "white" in shape]
    for shape in white_shape:
        cmds.setAttr(f"{shape}.overrideColor", 16)
    # colour_root_control("ctrl_root")


#----------------------------- CONSTRAINTS ------------------------------------
def constrain_2_items(output_item, input_item, con_type, values):
    parent_prefix = "pCon"
    point_prefix = "pointCon"

    translate_axes = ["X", "Y", "Z"]

    skip_translate = []
    # roate automatically skipped
    skip_rotate = ["x", "y", "z"]

    if values != "all": # Apply rotates if 'all' is specified
        for axis in translate_axes:
            if axis not in values:
                skip_translate.append(axis.lower())
    else: skip_rotate = [] 

    if con_type == "parent":
        constraint_name = f"{parent_prefix}_{input_item}"
    elif con_type == "point":
        constraint_name = f"{point_prefix}_{input_item}"

    # Check for existing constraints of the same type and delete them if so
    existing_constraints = cmds.listRelatives(input_item, type='constraint', allDescendents=False) or []
    
    for constraint in existing_constraints:
        if cmds.objectType(constraint) == 'parentConstraint' and con_type == 'parent':
            cmds.delete(constraint)
        elif cmds.objectType(constraint) == 'pointConstraint' and con_type == 'point':
            cmds.delete(constraint)
    
    # cr the new constraint !
    if con_type == "parent":
        cmds.parentConstraint(
            output_item, input_item, n=constraint_name, mo=1,
            skipTranslate=skip_translate, skipRotate=skip_rotate
        )

    elif con_type == "point":
        cmds.pointConstraint(
            output_item, input_item, n=constraint_name, mo=1,
            skip=skip_translate
        )

    # necessary order:
    # constrain_2_items("output", "input", "point", ["X", "Z"])
    # constrain_2_items("output", "input", "parent", ["Y"])

    # constrain_2_items("output", "input", "parent", 'all')


#------------------------------- GUIDES ---------------------------------------
def group_guide_misc_objects(object_list, module_name, unique_id, side):
    '''
    :: Create the top misc group hierarchy and parent the curve & joint 
    objects for the 'Deform Diagnostics' setup.
    ''' 
    print(f"object_list = {object_list}")
    parent_comp_grp = "grp_component_misc"
    comp_misc_grp = f"grp_misc_{module_name}_component_{unique_id}_{side}"
    
    if not cmds.objExists(parent_comp_grp):
        cmds.group(n=parent_comp_grp, em=1)
    if not cmds.objExists(comp_misc_grp):
        cmds.group(n=comp_misc_grp, em=1)
    
    children = cmds.listRelatives(parent_comp_grp, ad=1, s=0)
    print(f"Children = {children}")
    # Check if `comp_misc_grp` isn't parented to `parent_comp_grp`
    if children == None:
        cmds.parent(comp_misc_grp, parent_comp_grp)
    elif not comp_misc_grp in children:
        cmds.parent(comp_misc_grp, parent_comp_grp)
    
    # parent the items to the component group. 
    for item in object_list:
        cmds.parent(item, comp_misc_grp)
        
    return comp_misc_grp
    

def connect_guide(start_guide, end_guide):
    cmds.select(cl=1)
    joint_1 = cmds.joint(n=f"ddj_start_{start_guide.replace('xfm_guide_', '')}")
    joint_2 = cmds.joint(n=f"ddj_end_{start_guide.replace('xfm_guide_', '')}")
    cmds.select(cl=1)
    cmds.matchTransform(joint_1, start_guide, pos=1, scl=0, rot=0)
    cmds.matchTransform(joint_2, end_guide, pos=1, scl=0, rot=0)
    
    jnt_1_xform = cmds.xform(joint_1, q=1, rotatePivot=1, ws=1)
    jnt_2_xform = cmds.xform(joint_2, q=1, rotatePivot=1, ws=1)
    
    # constrain the joints!
    cmds.pointConstraint(start_guide, joint_1, n=f"pointCon_str_{start_guide.replace('xfm_guide_', '')}", w=1)
    cmds.pointConstraint(end_guide, joint_2, n=f"pointCon_end_{start_guide.replace('xfm_guide_', '')}", w=1)

    curve_name = f"cv_{start_guide.replace('xfm_', '')}"
    cmds.curve(d=1, n=curve_name, p=[jnt_1_xform, jnt_2_xform])
    cmds.setAttr(f"{curve_name}.overrideEnabled", 1)
    cmds.setAttr(f"{curve_name}.overrideDisplayType", 2)
    
    # if not cmds.objExists("grp_component_misc"):
    #     cmds.group(n=f"grp_component_misc", em=1)
    # cmds.parent(curve_name, joint_1, "grp_component_misc")

    # cluster the curve
    start_cluster = cmds.cluster(f"{curve_name}.cv[0]", n=f"cls_{start_guide.replace('xfm_guide_', '')}_cv0")
    end_cluster = cmds.cluster(f"{curve_name}.cv[1]", n=f"cls_{start_guide.replace('xfm_guide_', '')}_cv1")
    
    #for x in range(2):
    try:
        cmds.parent(start_cluster, start_guide)
        cmds.parent(end_cluster, end_guide)
    except cmds.warning():
        pass
    
    return curve_name, joint_1


def set_transformations(translation_dict, rotation_dict):
    for obj in translation_dict:
        # check if object exists in scene
        if not cmds.objExists(obj):
            print(f"Object: '{obj}' doesn't exist in the scene")
            continue

        current_trans = cmds.getAttr(f"{obj}.translate")[0]
        current_rot = cmds.getAttr(f"{obj}.rotate")[0]

        # check if the object is alreadyu at the specified positions
        if current_trans == translation_dict[obj] and current_rot == rotation_dict[obj]:
            print(f"Object: '{obj}' is already in the specified position")
            continue

        # Set the trans & rot values
        cmds.setAttr(f"{obj}.translate", *translation_dict[obj])
        cmds.setAttr(f"{obj}.rotate", *rotation_dict[obj])
        print(f"Set the trans & rot values for '{obj}' ")

    # set_transformations(system_pos, system_rot)

#--------------------------------- SKIN ---------------------------------------
def add_empty_skin_cluster(mesh, skin_name):
    new_skin_cluster = cr_node_if_not_exists(0, 'skinCluster', skin_name)
    mesh_shape = cmds.listRelatives(mesh, shapes=1, noIntermediate=True)[0]
    connect_attr(f"{mesh_shape}.worldMesh[0]", f"{skin_name}.input[0].inputGeometry") 
    connect_attr(f"{mesh}.worldMatrix[0]", f"{skin_name}.")


def create_skin_cluster(geometry_name, joint_names):
    # Create MSelectionList and add the geometry
    selection_list = om.MSelectionList()
    selection_list.add(geometry_name)
    geo_dag_path = om.MDagPath()
    selection_list.getDagPath(0, geo_dag_path)

    # Create MObjectArray for the joints
    joint_objects = om.MObjectArray()
    for joint_name in joint_names:
        selection_list.clear()
        selection_list.add(joint_name)
        joint_dag_path = om.MDagPath()
        selection_list.getDagPath(0, joint_dag_path)
        joint_objects.append(joint_dag_path.node())

    # Create the skinCluster
    skin_cluster_fn = oma.MFnSkinCluster()
    skin_cluster_fn.create(joint_objects, geo_dag_path.node())


def connect_inv_matrix_to_skin_cluster(jnt_MM, inv_mtx_name, skincluster_name):
    connect_attr(f"{jnt_MM}{Plg.mtx_sum_plg}", f"{inv_mtx_name}{Plg.inp_mtx_plg}")
    connect_attr(f"{inv_mtx_name}{Plg.out_mtx_plg}", f"{skincluster_name}.bindPreMatrix[0]")
    
    # import importlib
    # from Jmvs_tool_box.systems import utils
    # importlib.reload(utils)
    # utils.connect_inv_matrix_to_skin_cluster("MD_jnt_ik_spine_middle", "IM_MD_jnt_ik_spine_middle", "")


class ManualSkinCluster():
    def __init__(self, msh, joints_ls, skin_node_name, id):
        '''
        This class creates a skinCluster with the `cmds.createNode()` 
        command rather than the `cmds.skinCluster()` command. Therefore, 
        I can chain multiple of this custom skincluster stup on a single 
        mesh. Effectively mimicking the `-multi` flag on the `skinCluster`
        command that was added in Maya2024.
        
        # Excalidraw file to help visualise the setup:
        `Skin Setup` input & output hooks:
        input = mesh shape node (meshShape_name.inMesh)
        output = skinCluster node (skinCluster_name.outputGeometry[0])

        Connection plugs:
        skinCluster_name.outputGeometry[0] -> meshShape_name.inMesh (never reversed)

        Hierarchy of connections:
        |First_Skin_Setup
            |-Second_Skin_Setup
                |-etc,
                    |-Mesh_Shape
                    
        Args:
            msh (string): Name of geometry in scene.
            skin_node_name (string): Name for custom skincluster.
            id (int): Id for the new shape node's naming convention to 
                    avoid maya's renamign issues. 
        '''
        print(f" <¬ calling `ManualSkinCluster()`")
        # get mesh shape
        # msh_shp = get_object_shape(msh)

        # inp_shp, output_skn = self.custom_skin_cluster(msh, msh_shp, skin_node_name, id)
        # self.wire_joints_to_skin_cluster(output_skn, joints_ls)
        
        
        # self.initialise_weights_on_jvs_skin_clusters(msh, jnts_1, output_skn_1)
    

    def custom_skin_cluster(self, msh, skn_name, id):
        print(f"_msh_ = {msh}")
        
        # cr the skinCluster using `createNode` command 
        cr_node_if_not_exists(0, 'skinCluster',  skn_name)
        
        # Duplicate the shape as an imput to avoid a cycle when connecting outputGeometry back. 
        input_shp = f"inp_{msh}Shape_{id}"
        
        # duplicate the obj transform
        dupe = cmds.duplicate(msh)[0]
        cmds.select(dupe)
        # rename it's shape to s desired namespace
        for i in cmds.ls(sl=True, dag=True, shapes=True, l=True):
            cmds.rename(i, input_shp)
        cmds.select(cl=1)
        # parent the new shape to the obj's transform 
        cmds.parent(input_shp, msh, shape=True, relative=True)
        cmds.setAttr(f"{input_shp}.intermediateObject", 1)
        # delete the transform
        cmds.delete(dupe)
        
        # connect the input shape to the skincluster.
        # (use the input shape because the mesh's shape would create a cycle!)
        if msh.startswith("crv"):
            connect_attr(f"{input_shp}{Plg.wld_space_plg}", f"{skn_name}.input[0].inputGeometry.")
            connect_attr(f"{input_shp}.local", f"{skn_name}.originalGeometry[0].")
        else:
            print(f"`{msh}` does NOT begin w/ 'crv_' so it better be geometry!")
            connect_attr(f"{input_shp}.outMesh", f"{skn_name}.input[0].inputGeometry.")
        cmds.select(input_shp)
        
        return input_shp, skn_name


    def wire_joints_to_skin_cluster(self, skn_node, joints):
        # wire each joint influence to the custom skinCluster node!
        for i, jnt in enumerate(joints):
            cmds.connectAttr(f"{jnt}.worldMatrix[0]",  f'{skn_node}.matrix[{i}]', f=1)
            
            inv_matrix = cmds.getAttr(f'{jnt}.worldInverseMatrix[0]')
            cmds.setAttr(f'{skn_node}.bindPreMatrix[{i}]', inv_matrix, type='matrix')
            
            # skinning visualisation
            cmds.connectAttr(f'{jnt}.objectColorRGB', f'{skn_node}.influenceColor[{i}]', force=True)
            
            if not cmds.attributeQuery('liw', node=jnt, exists=True):
                cmds.addAttr(jnt, longName='lockInfluenceWeights', shortName='liw', attributeType='bool', defaultValue=False)
            cmds.connectAttr(f'{jnt}.liw', f'{skn_node}.lockWeights[{i}]', force=True)
    
    
    def initialise_weights_on_jvs_skin_clusters(self, msh, joints, skn_node):
        num_verts = cmds.polyEvaluate(msh, vertex=True)
        for vertex_index in range(num_verts):
            # set all to 1.0
            cmds.setAttr(f"{skn_node}.weightList[{vertex_index}].weights[0]", 1.0)
            # set other joints to 0.
            for jnt_index in range(1, len(joints)):
                cmds.setAttr(f'{skn_node}.weightList[{vertex_index}].weights[{jnt_index}]', 0.0)
    
    
    def set_weights_on_curve(self, jnt_dict, skn_node):
        '''
        Set the weights for specific joints on the custom slinCluster 
        specifically for one attached to a nurbsCurve.
           
        Args:
            jnt_dict: key(string)="name of joint", val(int)=cv number.
            skn_node(string): Name of custom skinCluster(SC). 
        
        *important: 
          - The order which the joints were wired to the SC is the order 
            of index that is used to set specific weights for specific 
            joints. SO, the list of joints' order wired, MUST be the same
            order used in the dictionary's keys. 
                 
          - setAttr settings work like so:
            .weightList[#] = cv *index (the number of the desired cv)
            .weights[0]" = joint *index (item num of joint in key list)
        '''
        for index, (jnt, cv) in enumerate(jnt_dict.items()):
            if type(cv) is list:
                print(f"A list, cv = {cv}")
                for i in cv:
                    cmds.setAttr(f"{skn_node}.weightList[{i}].weights[{index}]", 1.0)        
            else:
                print(f"Not a list, cv = {cv}")
                cmds.setAttr(f"{skn_node}.weightList[{cv}].weights[{index}]", 1.0)        
        
    
    def skinCluster_to_shape(self, skn, shp):
        # if "crv" in shp.split("_"): 
        #     shp_inp_atr = ".create"
        # else:
        #     pass
        try:
            cmds.connectAttr(f'{skn}.outputGeometry[0]', f'{shp}.inMesh', f=1)
        except RuntimeError as e:
            print(f"The target object attached the the custom SC isn't a mesh and must be a curve! Caught error: {e}")
            cmds.connectAttr(f'{skn}.outputGeometry[0]', f'{shp}.create', f=1)
            
            
            
        # shp_inp_atr = ".inMesh"
        # cmds.connectAttr(f'{skn}.outputGeometry[0]', f'{shp}{shp_inp_atr}', f=1)



#------------------------------------------------------------------------------
def joint_from_sel():
     sel = cmds.ls(sl=1, type="transform")

     for s in sel:
          new_name = cmds.rename(s, f"jnt_rig_{s}")
          cmds.joint(name=new_name, parent=None)

    
def align_source_rotX_to_target(rot_dict):
    '''
    # Description:
        Set the X (first item of a rotation list) to the same as the last iitem 
        in the dictonary's X int.
    # Attributes:
        rot_dict (dict): key: ori_guide name, value: ori_guide rotation list. 
    # Returns: N/A 
    '''
    # Get the first 'int' item from the target's rotation list.  
    target_rot = list(rot_dict.values())[-1]
    target_index_0 = target_rot[0]
    
    # New dict without the target item in it.
    src_rot_dict = {k:v for (k,v) in zip(list(rot_dict.keys())[:-1], list(rot_dict.values())[:-1])}

    for src_key, src_rot_val in src_rot_dict.items():
        print(f"src_key = {src_key}")
        # print(f"src_rot_val = {src_rot_val}")
        src_rot_val[0] = target_index_0
        print(f"new src_rot_val = {src_rot_val}")
        print("_ _ _")
        cmds.xform(src_key, rotation=src_rot_val, ws=1)

Rots_dictionary =  {
    'ori_quadLeg_knee_0_L': [-102.78287471567256, 34.07909129381282, -97.16610453396078],
    'ori_quadLeg_hip_0_L': [52.098700192501376, -22.22830827463846, -86.18971347166391]}

#--------------------------------- MATRIX -------------------------------------
class MIRRORAXIS(object):
    '''
    Variables that store the mirrored matrix multiplier.
    '''
    X = 'x'  # across X  (left right)
    Y = 'y'  # across Y  (up down)
    Z = 'z'  # across Z  (front back)

    X_MATRIX = nMatrix([[-1.0, 0.0, 0.0, 0.0],
                        [0.0, 1.0, 0.0, 0.0],
                        [0.0, 0.0, 1.0, 0.0],
                        [0.0, 0.0, 0.0, 1.0]])
    Y_MATRIX = nMatrix([[1.0, 0.0, 0.0, 0.0],
                        [0.0, -1.0, 0.0, 0.0],
                        [0.0, 0.0, 1.0, 0.0],
                        [0.0, 0.0, 0.0, 1.0]])
    Z_MATRIX = nMatrix([[1.0, 0.0, 0.0, 0.0],
                        [0.0, 1.0, 0.0, 0.0],
                        [0.0, 0.0, -1.0, 0.0],
                        [0.0, 0.0, 0.0, 1.0]])
    
    def __init__(self):
        pass


def clean_opm(obj):
    cmds.select(obj)
    OPM.OpmCleanTool()
    cmds.select(cl=1)


def calculate_matrix_offset(previous_pos, pos):
    # pos format = [0.0, 0.0, 0.0]
    offset = [p2 - p1 for p1, p2 in zip(previous_pos, pos)]
    return offset


def set_matrix(translation_ls, mtx_attr):
    # cr a translation matrix
    translation_matrix = [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        translation_ls[0], translation_ls[1], translation_ls[2], 1.0
        ]
    cmds.setAttr(mtx_attr, *translation_matrix, type='matrix')


def set_pos_mtx(translation_ls, mtx_attr):
    # cr a translation matrix
    translation_matrix = [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        translation_ls[0], translation_ls[1], translation_ls[2], 1.0
        ]
    cmds.setAttr(mtx_attr, *translation_matrix, type='matrix')


def wire_ofs_mtxIn0_1_to_1(source_pos_rot_dicts_ls, target_pos_rot_dicts_ls, 
                        src_index, tgt_index, target_mtx_name, set_matrix=True):
    '''
    # Description:
        -Create 2 temporary locators, 1 each for source amd target transforms.
        -Parents target to source (target becomes the child following). 
        -Set's `Target Locator.matrix` to  `target_mtx_name.matrixIn[0]`
        providing the transform offset so 'target' object us positioned 
        where it should be. 
    # Attributes:
        source_pos_rot_dicts_ls (list): Contains two dictionaries for the source 'Pos' & 'Rot'
        target_pos_rot_dicts_ls (list): Contains two dictionaries for the target 'Pos' & 'Rot'
        src_index (list): Access specific source dict with Index (like `[-1]`).
        tgt_index (list): Access specific target dict with Index.
        target_mtx_name (string): Name of the MultMatrix to set matrixIn[0] to
        set_matrix (bool): True = set the matrix on 'target_mtx_name' bode
    # Returns:
        tgt_loc_matrix (matrix list): 16 element matrix list. 
    '''
    # get the pos and rot dicts from arg list 'source_pos_rot_dicts_ls'
    source_pos_dict = source_pos_rot_dicts_ls[0]
    source_rot_dict = source_pos_rot_dicts_ls[-1]
    # get the specific index with 'dict_index[0]'
    source_pos_dict_index = dict(list(source_pos_dict.items())[src_index[0]::])
    source_rot_dict_index = dict(list(source_rot_dict.items())[src_index[0]::])

    target_pos_dict = target_pos_rot_dicts_ls[0]
    target_rot_dict = target_pos_rot_dicts_ls[-1]
    # get the specific index with 'dict_index'
    target_pos_dict_index = dict(list(target_pos_dict.items())[tgt_index[0]::])
    target_rot_dict_index = dict(list(target_rot_dict.items())[tgt_index[0]::])

    print(f"source_pos_dict_index = {source_pos_dict_index}")
    print(f"target_pos_dict_index = {target_pos_dict_index}")

    # build the temp locators
    src_tgt_temp_loc = []
    for (src_key, src_pos_val), (_, src_rot_val), (tgt_key, tgt_pos_val), (_, tgt_rot_val) in zip(
                                                                                            source_pos_dict_index.items(), 
                                                                                            source_rot_dict_index.items(), 
                                                                                            target_pos_dict_index.items(), 
                                                                                            target_rot_dict_index.items()
                                                                                            ):
        # source locator
        src_loc_nm = f"loc_temp_{src_key}"
        src_tgt_temp_loc.append(src_loc_nm)
        cmds.spaceLocator(n=src_loc_nm)
        cmds.xform(src_loc_nm, t=src_pos_val, ws=1)
        cmds.xform(src_loc_nm, rotation=src_rot_val, ws=1)

        tgt_loc_nm = f"loc_temp_{tgt_key}"
        src_tgt_temp_loc.append(tgt_loc_nm)
        cmds.spaceLocator(n=tgt_loc_nm)
        cmds.xform(tgt_loc_nm, t=tgt_pos_val, ws=1)
        cmds.xform(tgt_loc_nm, rotation=tgt_rot_val, ws=1)
        
    # parent target to source
    cmds.parent(src_tgt_temp_loc[-1], src_tgt_temp_loc[0])
    
    # get matrix & set on the MM atr
    tgt_loc_matrix = cmds.getAttr(f"{src_tgt_temp_loc[-1]}.matrix")
    if set_matrix:
        cmds.setAttr(f"{target_mtx_name}{Plg.mtx_ins[0]}", *tgt_loc_matrix, type="matrix")
    
    # delete the temp locs
    cmds.delete(src_tgt_temp_loc[0])

    return tgt_loc_matrix

    ''' ------------------------------------------------------------------------------------------------------ '''
def wire_TOE_ofs_mtxIn0_1_to_1(source_pos_rot_dicts_ls, target_pos_rot_dicts_ls, 
                    src_index, tgt_index, target_mtx_name, set_matrix=True):
    '''
    # Description:
        -Create 2 temporary locators, 1 each for source amd target transforms.
        -Parents target to source (target becomes the child following). 
        -Set's `Target Locator.matrix` to  `target_mtx_name.matrixIn[0]`
        providing the transform offset so 'target' object us positioned 
        where it should be. 
    # Attributes:
        source_pos_rot_dicts_ls (list): Contains two dictionaries for the source 'Pos' & 'Rot'
        target_pos_rot_dicts_ls (list): Contains two dictionaries for the target 'Pos' & 'Rot'
        src_index (list): Access specific source dict with Index (like `[-1]`).
        tgt_index (list): Access specific target dict with Index.
        target_mtx_name (string): Name of the MultMatrix to set matrixIn[0] to
        set_matrix (bool): True = set the matrix on 'target_mtx_name' bode
    # Returns:
        tgt_loc_matrix (matrix list): 16 element matrix list. 
    '''
    # get the pos and rot dicts from arg list 'source_pos_rot_dicts_ls'
    source_pos_dict = source_pos_rot_dicts_ls[0]
    source_rot_dict = source_pos_rot_dicts_ls[-1]
    # get the specific index with 'dict_index[0]'
    source_pos_dict_index = dict(list(source_pos_dict.items())[src_index[0]::])
    source_rot_dict_index = dict(list(source_rot_dict.items())[src_index[0]::])

    target_pos_dict = target_pos_rot_dicts_ls[0]
    target_rot_dict = target_pos_rot_dicts_ls[-1]
    # get the specific index with 'dict_index'
    target_pos_dict_index = dict(list(target_pos_dict.items())[tgt_index[0]::])
    target_rot_dict_index = dict(list(target_rot_dict.items())[tgt_index[0]::])

    # print(f"source_pos_dict_index = {source_pos_dict_index}")
    # print(f"target_pos_dict_index = {target_pos_dict_index}")

    # build the temp locators
    src_temp_loc = []
    tgt_temp_loc = []
    for (src_key, src_pos_val), (_, src_rot_val), (tgt_key, tgt_pos_val), (_, tgt_rot_val) in zip(
                                                                                            source_pos_dict_index.items(), 
                                                                                            source_rot_dict_index.items(), 
                                                                                            target_pos_dict_index.items(), 
                                                                                            target_rot_dict_index.items()
                                                                                            ):
        # source locator
        src_loc_nm = f"loc_temp_{src_key}"
        src_temp_loc.append(src_loc_nm)
        cmds.spaceLocator(n=src_loc_nm)
        cmds.xform(src_loc_nm, t=src_pos_val, ws=1)
        cmds.xform(src_loc_nm, rotation=src_rot_val, ws=1)

        tgt_loc_nm = f"loc_temp_{tgt_key}"
        tgt_temp_loc.append(tgt_loc_nm)
        cmds.spaceLocator(n=tgt_loc_nm)
        cmds.xform(tgt_loc_nm, t=tgt_pos_val, ws=1)
        cmds.xform(tgt_loc_nm, rotation=tgt_rot_val, ws=1)
        
    # parent target to source
    src_index_int = src_index[0]
    tgt_index_int = tgt_index[0]
    print(f" & src_index_int = {src_index_int}")
    print(f" & tgt_index_int = {tgt_index_int}")
    print(f" ")
    print(f" & src_temp_loc = {src_temp_loc}")
    print(f" & tgt_temp_loc = {tgt_temp_loc}")
    print(f" ")
    print(f" & src_temp_loc[src_index_int] = {src_temp_loc[src_index_int]}")
    print(f" & tgt_temp_loc[src_index_int] = {tgt_temp_loc[tgt_index_int]}")
    # cmds.parent(src_tgt_temp_loc[-1], src_tgt_temp_loc[0])
    cmds.parent(tgt_temp_loc[tgt_index_int], src_temp_loc[src_index_int])
    
    # get matrix & set on the MM atr
    tgt_loc_matrix = cmds.getAttr(f"{tgt_temp_loc[tgt_index_int]}.matrix")
    if set_matrix:
        cmds.setAttr(f"{target_mtx_name}{Plg.mtx_ins[0]}", *tgt_loc_matrix, type="matrix")
    
    # delete the temp locs
    for tgt_loc, src_loc in zip(tgt_temp_loc, src_temp_loc):
        cmds.delete(tgt_loc, src_loc)

    return tgt_loc_matrix

    ''' ------------------------------------------------------------------------------------------------------ '''


def matrix_control_FowardKinematic_setup(fk_source_ctrl, fk_target_ctrl, fk_local_object):
    '''
    Description:
        cr a MM node to wire the target ctrl to be matrix parented to the source.
        While the target keeps all its transformations.
    Arguments:
        fk_source_ctrl (string): Parent control that will drive the target.
        fk_target_ctrl (string): Control We want "parenting" to the source.
        fk_local_object (string): Temporary a child object(usually locactor) that is where we want the target to be.
    '''
    MM_ctrl_fk = f"MM_{fk_target_ctrl}"
    cr_node_if_not_exists(1, 'multMatrix', MM_ctrl_fk)
    # get the local matrix so the object isn't connected. 
    get_matrix = cmds.getAttr(f"{fk_local_object}.matrix")
    cmds.setAttr(f"{MM_ctrl_fk}{Plg.mtx_ins[0]}", *get_matrix, type="matrix")    
    connect_attr(f"{fk_source_ctrl}{Plg.wld_mtx_plg}", f"{MM_ctrl_fk}{Plg.mtx_ins[1]}")
    connect_attr(f"{MM_ctrl_fk}{Plg.mtx_sum_plg}", f"{fk_target_ctrl}{Plg.opm_plg}")


def matrix_to_trs(mtx):
    '''
    Explanation: Takes a flat matrix list and returns its list of translation values and
    a list of rotation values. 

    Args:
    mtx (list): matrix float list 
    '''
    # # Convert list to MMatrix
    # maya_mtx = om.MMatrix([mtx[i:i+4] for i in range(0, 16, 4)])
    
    # Cr a direct contructor from a flat list of 16 float values
    maya_mtx = om.MMatrix(mtx)
    
    # Create transformation matrix wrapper
    transform = om.MTransformationMatrix(maya_mtx)
    
    # Get translation
    translation = transform.translation(om.MSpace.kTransform)
    translation_ls = [translation.x, translation.y, translation.z]
    
    # Get rotation as Euler (in radians), then convert to degrees
    euler_rot = transform.rotation()
    rotation_ls = [math.degrees(euler_rot.x),
                   math.degrees(euler_rot.y),
                   math.degrees(euler_rot.z)]
    
    return translation_ls, rotation_ls


def trs_to_matrix(translation_ls, rotation_ls):
    '''
    Explanation: Takes a list of translation values and a list of 
    rotation values and converts them into a flattened matrix list.

    Args:
        translation_ls (list): translation float list [#.#, #.#, #.#] 
        rotation_ls (list): rotation float list 
    '''
    # Convert rotation from degrees to radians
    rx, ry, rz = [math.radians(x) for x in rotation_ls]
    
    # Create an MEulerRotation
    euler_rot = om.MEulerRotation(rx, ry, rz)
    
    # Create an MTransformationMatrix
    transform = om.MTransformationMatrix()
    transform.setRotation(euler_rot)
    transform.setTranslation(om.MVector(*translation_ls), om.MSpace.kTransform)
    
    # Flattern to MMatrix
    flat_mtx = list(transform.asMatrix())
    
    return flat_mtx


def make_raw_matrix(translation_ls, rotation_ls):
    '''
    Description:
        Builds a 4x4 MMatrix from translation_ls + rotation_ls (XYZ)
    '''
    # Convert rotation from degrees to radians
    rx, ry, rz = [math.radians(x) for x in rotation_ls]
    
    # Create an MEulerRotation
    euler_rot = om.MEulerRotation(rx, ry, rz)
    
    # Create an MTransformationMatrix
    m_transform = om.MTransformationMatrix()
    m_transform.setRotation(euler_rot)
    m_transform.setTranslation(om.MVector(*translation_ls), om.MSpace.kTransform)

    return m_transform.asMatrix()


def set_transformation_matrix(translation_ls, rotation_ls, mtx_attr):
    '''
    Explanation: 
    Sets the matrix of an object's matrix attribute with desired translation
    and rotation values provided.

    Args:
    translation_ls (list): translation float list [#.#, #.#, #.#] 
    rotation_ls (list): rotation float list
    mtx_attr (object.matrix): object name and matrix attribute. 
    '''
    new_matrix = trs_to_matrix(translation_ls, rotation_ls)
    cmds.setAttr(mtx_attr, new_matrix, type='matrix')


def mtxCon_no_ofs(driver, driven):
        MM = f"MM_{driven}"
        cr_node_if_not_exists(1, "multMatrix", MM)
        connect_attr(f"{driver}{Plg.wld_mtx_plg}", f"{MM}{Plg.mtx_ins[1]}")
        connect_attr(f"{MM}{Plg.mtx_sum_plg}", f"{driven}{Plg.opm_plg}")
        return MM


def invert_sign(values_ls):
    '''
    Returns:
        flipped_ls (list): Opposite values
    '''
    flipped_ls = [-v for v in values_ls]
    return flipped_ls


pos_dict = {"shoulder":[47.19038772583008, 202.90135192871094, -8.0671968460083], 
            "elbow":[0.0, 0.0, -30.0]} 

rot_dict = {"shoulder":[47.19038772583008, 202.90135192871094, -8.0671968460083], 
            "elbow":[11.785177009735838, -19.999999111538447, -29.999992562293663]
} 


def list_to_mmatrix(flat_list):
    """Convert a 16-element list into an MMatrix."""
    return om.MMatrix(flat_list)

def mmatrix_to_list(mmatrix):
    """Flatten an MMatrix back into a 16-element list."""
    return [mmatrix[i] for i in range(16)]#[mmatrix[i][j] for i in range(4) for j in range(4)]

def compute_offset_matrix(child_flat, parent_flat):
    """Compute child * inverse(parent) as flattened list."""
    child_m = list_to_mmatrix(child_flat)
    parent_m = list_to_mmatrix(parent_flat)
    offset_m = child_m * parent_m.inverse()
    return mmatrix_to_list(offset_m)

def compute_final_matrix(parent_flat, offset_flat):
    """Compute final child world matrix = parent * offset."""
    parent_m = om.MMatrix(parent_flat)
    offset_m = om.MMatrix(offset_flat)
    final_m = parent_m * offset_m
    return [final_m[i] for i in range(16)]

def matrix_parent_con(parent, child, pos_dict, rot_dict):
    parent_matrix = trs_to_matrix(pos_dict[parent], rot_dict[parent])
    child_matrix  = trs_to_matrix(pos_dict[child],  rot_dict[child])

    elbow_offset_matrix = compute_offset_matrix(child_matrix, parent_matrix)
    elbow_final_matrix = compute_final_matrix(parent_matrix, elbow_offset_matrix)
    
    print(f"elbow_offset_matrix = {elbow_offset_matrix}")
    print(f"elbow_final_matrix = {elbow_final_matrix}")

    mm_node = f"{child}_mm"
    cmds.createNode("multMatrix", name=mm_node)
    # Now you can feed it into setAttr
    cmds.setAttr(f"{mm_node}.matrixIn[0]", *elbow_offset_matrix, type="matrix")
    cmds.connectAttr(parent + ".worldMatrix[0]", mm_node + ".matrixIn[1]", f=True)

    return mm_node

#------------------------------- RAW DATA -------------------------------------
def get_constant_attr_from_constant_dict(constant_dict):
    return {
        list(constant_dict.keys())[-3]:list(constant_dict.values())[-3],
        list(constant_dict.keys())[-2]:list(constant_dict.values())[-2],
        list(constant_dict.keys())[-1]:list(constant_dict.values())[-1]
        }


def return_module_output_hook_plug(output_hook_attr, mdl_nm, unique_id, side):
    '''
    # Description:
    # Arguments:
        output_hook_attr (string): A module's ouput hook matrix list of 
                                     attrs. e.g: "fk_centre" for root module
                                     or "skn_top" for spine module.
        mdl_nm (string): Name of Module.
        unique_id (string): Name of unique_id of module.
        side (string): Name of side of module.
    # Return: 

    '''
    print(f" * output_hook_attr = `{output_hook_attr}`")

    output_grp_name = f"grp_Outputs_{mdl_nm}_{unique_id}_{side}"
    output_mtx_name = f"mtx_{mdl_nm}_{output_hook_attr}"

    print(f" * output_grp_name = `{output_grp_name}`")
    print(f" * output_mtx_name = `{output_mtx_name}`")

    output_hook_mtx_plg_name = f"{output_grp_name}.{output_mtx_name}"
    print(f" * output_hook_mtx_plg_name = `{output_hook_mtx_plg_name}`")

    return output_hook_mtx_plg_name


def return_output_hook_object(output_hook_attr, search_type="transform", case_sensitive=False):
    """
    # Description: 
        Get the name of the Output Hook matrix obj that has the matrix data to 
        be plugged into its Hook plug on th emodules Ouput Group. 
    # Arguments:
        output_hook_attr (string): A module's ouput hook matrix list of 
                                attrs. e.g: "fk_centre" for root module
                                or "skn_top" for spine module.
        search_type (str): Type of Maya object to search for
        case_sensitive (bool): If False, does case-insensitive search
    # Returns:
        matching_objects (str): Name of the found object, or None if no object 
                                found
    """
    parts = output_hook_attr.split('_')
    
    # string1 = first two parts joined
    string1 = '_'.join(parts[0:2])
    
    # string2 = all remaining parts joined
    string2 = '_'.join(parts[2:])
    
    # print(f"string1 = {string1}")
    # print(f"string2 = {string2}")

    # Normalize strings for case-insensitive search
    if not case_sensitive:
        string1 = string1.lower()
        string2 = string2.lower()
    
    # get all objects once (slowest operation)
    all_objects = cmds.ls(type=search_type) or []
    
    # single-pass going thru
    matching_objects = []
    for obj in all_objects:
        obj_name = obj.split('|')[-1]  # Get short name
        
        # store var for comparison
        test_name = obj_name if case_sensitive else obj_name.lower()
        
        # check for both strings with string1 at beginning
        if (test_name.startswith(string1) and 
            string2 in test_name):
            matching_objects.append(obj)
    
    if not matching_objects:
        cmds.warning(f"No Output Hook Matrix objects found starting with '{string1}' and containing '{string2}'")
        return None
    elif len(matching_objects) == 1:
        return matching_objects[0]
    else:
        cmds.warning(f"Multiple Hook Output Matrix objects found: {matching_objects}")
        return matching_objects[0]  # Return first match
    

#--------------------------------- WIDGET -------------------------------------
@contextmanager
def block_widget_signals(widget):
    '''
    # Description: 
        Temporarily block signals from a widget.
    # Arguments:
        widget (qt): QT widget.
    # Returns: N/A
    '''
    blocker = QSignalBlocker(widget)
    try:
        yield
    finally:
        blocker.unblock()

