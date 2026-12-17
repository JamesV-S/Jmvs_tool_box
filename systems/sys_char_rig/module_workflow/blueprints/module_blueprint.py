
import importlib
import maya.cmds as cmds

''' in 'main.py' set the directory of the four folders for this workflow '''
from systems.sys_char_rig.module_workflow.data_managers import module_data_manager

from utils import (
    utils
)

importlib.reload(module_data_manager)
importlib.reload(utils)

class ModuleBP:
    def __init__(self, data_manager):
        # print(f"ModuleBP -> data_manager = {data_manager}")
        
        # self.dm = module_data_manager.ModuleDataManager("ModuleBP", data_manager) # data_manager
        self.dm: module_data_manager.ModuleDataManager = data_manager
        # print(f"ModuleBP -> data_manager = {data_manager}")


    # Phase 1 - foundation
    def cr_input_output_groups(self, output_global=False):
        '''
        # Description:
            Creates the 'Input' & 'Output' groups for this module. These are 
            specialised nodes that store custom matrix data to allow the module 
            to be driven(Input) or be the driver(Output) for other modules, etc. 
        # Args:
            output_global (boolean): If True, add globalScale attr to the output group.
        # Returns:
            input_grp (string): Group for input data for this module.
            outputs_grp (string): Group for Ouput data for this module.
        '''
        # create input & output groups
        input_grp = f"grp_Inputs_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        outputs_grp = f"grp_Outputs_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        utils.cr_node_if_not_exists(0, "transform", input_grp)
        utils.cr_node_if_not_exists(0, "transform", outputs_grp)
        
        # Input grp
        utils.add_float_attrib(input_grp, [self.dm.global_scale_attr], [0.01, 999], True) 
        cmds.setAttr(f"{input_grp}.{self.dm.global_scale_attr}", 1, keyable=0, channelBox=0)
        utils.add_attr_if_not_exists(input_grp, "base_mtx", 'matrix', False)
        utils.add_attr_if_not_exists(input_grp, "hook_mtx", 'matrix', False)
        
        if output_global:
            utils.add_float_attrib(outputs_grp, [self.dm.global_scale_attr], [0.01, 999], True)
            try:
                print(f"True `output_global`")

                cmds.setAttr(f"{outputs_grp}.{self.dm.global_scale_attr}", 1, keyable=0, channelBox=0)
            except RuntimeError as e: 
                print(e)

        return input_grp, outputs_grp
    

    def add_outputs_matrix_attr(self, outputs_grp, output_hook_atr_list):
        '''
        # Description:
            Add custom matrix attribute to ouptut group -> this matrix lets other modules follow.
        # Args:
            outputs_grp (string): Outputgrpup for this module. 
            output_hook_atr_list (list): List of names for matrix attr.
        # Returns: N/A
        '''
        for mtx_name in output_hook_atr_list:
            utils.add_attr_if_not_exists(outputs_grp, 
                                         f"mtx_{self.dm.mdl_nm}_{mtx_name}", 
                                        'matrix', False)

    # Module setup
    def wire_input_grp(self, input_grp, global_scale_plg, base_mtx_plg, hook_mtx_plg):
        '''
        # Description:
            Connect the 'global_scale', 'base_mtx', and 'hook_mtx' plugs (retrieved 
            from 'external_plg_dict' and connect into the corresponding plug in the 
            Input grp!)
        # Args:
            input_grp (string): Outputgrpup for this module.
            global_scale_plg (plug): External glabal scale attr plug
            base_mtx_plg (plug): External base matrix attr plug
            hook_mtx_plg (plug): External hook matrix attr plug
        # Returns:N/A
        '''
        # connect the global scale
        utils.connect_attr(global_scale_plg, f"{input_grp}.globalScale")
        # connect the base plug
        utils.connect_attr(base_mtx_plg, f"{input_grp}.base_mtx")
        # connect the hook plug
        utils.connect_attr(hook_mtx_plg, f"{input_grp}.hook_mtx")


    def group_ctrls(self, ctrl_ls, ctrl_type):
        '''
        # Description:
            Creates control group for a list of ctrls.
        # Args:
            ctrl_ls (list): list of given controls.
            ctrl_type (string): Name for the ctrl_grp.
        # Returns:
            child_ctrl_grp (string): Name of ctrl child grp
        '''
        # If the parent ctrl_grp doesn't exist make it:
        module_control_grp = f"grp_ctrls_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        if not cmds.objExists(module_control_grp):
            utils.cr_node_if_not_exists(0, "transform", module_control_grp)

        child_ctrl_grp = f"grp_ctrl_{ctrl_type}_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        utils.cr_node_if_not_exists(0, "transform", child_ctrl_grp)

        for ctrl in ctrl_ls:
            cmds.parent(ctrl, child_ctrl_grp)
        cmds.parent(child_ctrl_grp, module_control_grp)
        cmds.select(cl=1)

        return child_ctrl_grp


    def cr_logic_group(self):
        logic_grp = f"grp_logic_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        utils.cr_node_if_not_exists(0, "transform", logic_grp)
        return logic_grp
    
    def cr_joint_group(self):
        logic_grp = f"grp_joints_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        utils.cr_node_if_not_exists(0, "transform", logic_grp)
        return logic_grp
    
    def cr_type_group(self, _type):
        grp = f"grp_{_type}_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        utils.cr_node_if_not_exists(0, "transform", grp)
        return grp

    # Phase 2 - Module operations shared by multiple modules but not all
    def cr_typ_jnt_chain(self, pref, skeleton_pos_dict, skeleton_rot_dict, reverse_direction=False):
        '''
        # Description:
           Creates a basic desired joint chain, naming, position and direction all 
           taken care of. 
        # Args:
            pref (string): name of the joint chain type.
            skeleton_pos_dict (dict): key = name of Ext iteration (Ext#), value = positonal data.
            skeleton_rot_dict (dict): key = name of Ext iteration (Ext#), value = rotational data.
            reverse_direction (bool): If True, the joint chain is reversed.
        # Returns:
            jnt_ls (list): The list of joints within the chain.
        '''
        cmds.select(cl=True)
        jnt_chain_ls = []
        # reverse the positon data
        # need to figure out how I need to flip or minus the rotate values (for when they have just 0.0 or a value.)
        # That'll consist of flipping the primary axis & 
        
        for name in skeleton_pos_dict:
            jnt_nm = f"jnt_{pref}_{self.dm.mdl_nm}_{name}_{self.dm.unique_id}_{self.dm.side}"
            jnt_chain_ls.append(jnt_nm)
            cmds.joint(n=jnt_nm)
            if reverse_direction:
                # reverse the rot pos dict 
                print(f"skeleton_pos_dict = {skeleton_pos_dict}")
                print(f"skeleton_rot_dict = {skeleton_rot_dict}")
                rev_skel_pos = utils.reverse_values_dict(skeleton_pos_dict)
                rev_skel_rot = utils.reverse_values_dict(skeleton_rot_dict)
                print(f"rev_skel_pos = {rev_skel_pos}")
                print(f"rev_skel_rot = {rev_skel_rot}")
                cmds.xform(jnt_nm, translation=rev_skel_pos[name], worldSpace=True)
                cmds.xform(jnt_nm, rotation=rev_skel_rot[name], worldSpace=True)
            else:
                cmds.xform(jnt_nm, translation=skeleton_pos_dict[name], worldSpace=True)
                cmds.xform(jnt_nm, rotation=skeleton_rot_dict[name], worldSpace=True)
            cmds.makeIdentity(jnt_nm, a=1, t=0, r=1, s=0, n=0, pn=1)
        utils.clean_opm(jnt_chain_ls[0])

        return jnt_chain_ls

    
    def logic_jnt_distances(self, skel_num, skel_pos_dict):
        '''
        # Description:
            Need to store the distances of the the limb, (to be used for PINNING! & More).
            Stored in a dictionary with each item being the distance going through the list of skel positions.
            Last item in dict is 'start to end' distance
        # Args:
            skel_num (int): number of joints in the module's skeleton.
            skel_pos_dict (dict): key=Name skel pos component, value=Positional data.
        # Returns:
            d_skel_dict (dict): key=Name '*component_*component', value= Int length.
        '''
        # print(f"skel_num = {skel_num}")
        d_skel_dict = {}
        for x in range(skel_num):
            # get distances through the skel pos dict and add to the dictionary. 
            try:
                # print(f"{list(skel_pos_dict.keys())[x]}, {list(skel_pos_dict.keys())[x+1]}")
                d = utils.get_distance(f"skel_jnt_sequence_{x}", list(skel_pos_dict.values())[x], list(skel_pos_dict.values())[x+1])
                d_skel_dict[f"{list(skel_pos_dict.keys())[x]}_{list(skel_pos_dict.keys())[x+1]}"] = d
            except IndexError:
                pass
        # Add start end distance to dictionary -> hip_ankle
        d_start_end = utils.get_distance("start_end", list(skel_pos_dict.values())[0], list(skel_pos_dict.values())[3])
        d_skel_dict[f"{list(skel_pos_dict.keys())[0]}_{list(skel_pos_dict.keys())[3]}"] = d_start_end
        print(d_skel_dict)

        '''{
        'hip_knee': 29.73453085918653, 
        'knee_calf': 29.79762073881076, 
        'calf_ankle': 14.904801745021047, 
        'ankle_ball': 5.432754706587857, 
        'ball_end': 6.2893240637222405, 
        'hip_ankle': 67.50895722456278
        }'''

        return d_skel_dict


    def wire_fk_ctrl_setup(self, inputs_grp, limbRt_ctrl, fk_ctrl_list, fk_pos_dict, fk_rot_dict):
        '''
        # Description:
            FK logic setup
                - Create a base & limbRt multMatrix node, to them wire to
                    a BM setup.
                    The BM setup is for the fk control parent t.b.a. to 
                    be driven by translation & rotation of the limbRt ctrl
                    and toggle the rotation following with the 'follow' atr
                    on the parent control.   
                - Connect the parent fk control to the BM to follow the 
                    `limbRt_ctrl`
                - setup the fk controls with MM method.
                - connect ctrl rotates to fk joints rotates 
                    (direct or constraint -> depends on the module setup)
                (Temporary locators are used to position the fk control's 
                with rotation data, using the locators local space matrix
                as an offset. After the data is passed to the control 
                correctly, temp locs r deleted)  
        # Args:
            input_grp (string): Group for input data for this module.
            limbRt_ctrl (string): Name of the control to act as the root 
                                control that the fk controls follow
            fk_ctrl_list (list): fk control names in a list.
            fk_pos_dict (dict): key=fk control name, value=Pos data.
            fk_rot_dict (dict): key=fk control name, value=Rot data.
        # Returns:
            BM_T_limb (utility): Limb root ctrl's matrix follow. 
        '''
        # Add follow attr to fk 'first parent' ctrl.
        follow_attr = f"Follow_{self.dm.mdl_nm}"
        utils.add_locked_attrib(fk_ctrl_list[0], ["Follows"])
        utils.add_float_attrib(fk_ctrl_list[0], [follow_attr], [0.0, 1.0], True)
        cmds.setAttr(f"{fk_ctrl_list[0]}.{follow_attr}", 1)
        # cr blendMatrix setup to feed to fk ctrl/rigJnt 'first parent'.
        MM_limbBase = f"MM_{self.dm.mdl_nm}_fklimb_Base_{self.dm.unique_id}_{self.dm.side}"
        MM_limbRtCtrl = f"MM_{self.dm.mdl_nm}_fklimb_rootCtrl_{self.dm.unique_id}_{self.dm.side}"
        BM_T_limb = f"BM_{self.dm.mdl_nm}_T_fklimb_blend_{self.dm.unique_id}_{self.dm.side}"
        BM_R_limb = f"BM_{self.dm.mdl_nm}_R_fklimb_blend_{self.dm.unique_id}_{self.dm.side}"
        utils.cr_node_if_not_exists(1, 'multMatrix', MM_limbBase)
        utils.cr_node_if_not_exists(1, 'multMatrix', MM_limbRtCtrl)
        utils.cr_node_if_not_exists(1, 'blendMatrix', BM_T_limb, 
                                    {"target[0].scaleWeight":0, 
                                     "target[0].shearWeight":0,
                                     f"target[0].rotateWeight":0,
                                     f"target[0].translateWeight":1,
                                     f"target[0].weight": 1
                                     })
        utils.cr_node_if_not_exists(1, 'blendMatrix', BM_R_limb, 
                                            {"target[0].scaleWeight":0, 
                                             "target[0].shearWeight":0,
                                             f"target[0].rotateWeight":1,
                                             f"target[0].translateWeight":0,
                                             })
        
        # wire to the limbRtBAse -> It's going into the fk 'first parent', so need it's pos(fk 'first parent'). 
        utils.set_transformation_matrix(list(fk_pos_dict.values())[0], list(fk_rot_dict.values())[0], f"{MM_limbBase}{utils.Plg.mtx_ins[0]}")
        utils.connect_attr(f"{inputs_grp}.base_mtx", f"{MM_limbBase}{utils.Plg.mtx_ins[1]}")
            # MM_limbRtCtrl
        utils.set_transformation_matrix([0.0, 0.0, 0.0], list(fk_rot_dict.values())[0], f"{MM_limbRtCtrl}{utils.Plg.mtx_ins[0]}")
        utils.connect_attr(f"{limbRt_ctrl}{utils.Plg.wld_mtx_plg}", f"{MM_limbRtCtrl}{utils.Plg.mtx_ins[1]}")
        # BlendMatrix setup:
            # wire BM.inp_mtx            
        utils.connect_attr(f"{MM_limbBase}{utils.Plg.mtx_sum_plg}", f"{BM_T_limb}{utils.Plg.inp_mtx_plg}")
        utils.connect_attr(f"{BM_T_limb}{utils.Plg.out_mtx_plg}", f"{BM_R_limb}{utils.Plg.inp_mtx_plg}")
            # wire BM.tgt_mtx[0]
        utils.connect_attr(f"{MM_limbRtCtrl}{utils.Plg.mtx_sum_plg}", f"{BM_T_limb}{utils.Plg.target_mtx[0]}")
        utils.connect_attr(f"{MM_limbRtCtrl}{utils.Plg.mtx_sum_plg}", f"{BM_R_limb}{utils.Plg.target_mtx[0]}")
            # wire BM.out_mtx -> fk root control .opm
        utils.connect_attr(f"{BM_R_limb}{utils.Plg.out_mtx_plg}", f"{fk_ctrl_list[0]}{utils.Plg.opm_plg}")
            # wire the follow attribute to BM
        utils.connect_attr(f"{fk_ctrl_list[0]}.{follow_attr}", f"{BM_R_limb}.target[0].weight")
        
        # create temp locators
        temp_loc_ls = []
        for (key, pos_val), (key, rot_val) in zip(fk_pos_dict.items(), fk_rot_dict.items()):
            loc_name = key.replace('ctrl_fk_', 'loc_temp_')# "ctrl_fk_bipedArm_'first parent'_0_L"
            temp_loc_ls.append(loc_name)
            cmds.spaceLocator(n=loc_name)
            cmds.xform(loc_name, t=pos_val, ws=1)
            cmds.xform(loc_name, rotation=rot_val, ws=1)
        try:
            for i in range(len(temp_loc_ls)):
                cmds.parent(temp_loc_ls[i+1],temp_loc_ls[i])
        except IndexError:
            pass
        
        # iterate through the fk ctrl list with rule: 
            # > Skip first iteration (first fk ctrl is done above with limbRt ctrl)
            # > fk_source_ctrl[x-1], fk_target_ctrl[x], fk_local_object[x]
        for x in range(1, len(fk_ctrl_list)):
            utils.matrix_control_FowardKinematic_setup(fk_ctrl_list[x-1], fk_ctrl_list[x], temp_loc_ls[x])

        # delete the locators
        cmds.delete(temp_loc_ls[0])
        
        return BM_R_limb


    def wire_ik_ctrl_end(self, inputs_grp, limbRt_ctrl, ik_ctrl_list):
        '''
        # Description:
            Drive the end ik control of the module, bledning between the 'limbRt_ctrl' 
            and the 'inputs_grp.base_mtx'.
        # Args:
            inputs_grp (string): Group for input data for this module.
            limbRt_ctrl (string): Limb Root control. 
            ik_ctrl_list (list): Contains ik control names.
        # Returns: N/A 
        '''
        ik_ctrl_pv = ik_ctrl_list[-1]
        ik_tgt_nm = ik_ctrl_pv.split('_')[-3]
        print(f"ik_ctrl_pv = `{ik_ctrl_pv}`")
        print(f"limbRt_ctrl = `{limbRt_ctrl}`")
        print(f"ik_tgt_nm = `{ik_tgt_nm}`")        

        # Add follow attr to ik shoulder ctrl
        follow_attr = f"Follow_{self.dm.mdl_nm}"
        utils.add_locked_attrib(ik_ctrl_pv, ["Follows"])
        utils.add_float_attrib(ik_ctrl_pv, [follow_attr], [0.0, 1.0], True)
        cmds.setAttr(f"{ik_ctrl_pv}.{follow_attr}", 1)
        # cr blendMatrix setup to feed to ik ctrl/rigJnt shoulder. 
        MM_ikBase = f"MM_{self.dm.mdl_nm}_{ik_tgt_nm}Ik_limbRtBase_{self.dm.unique_id}_{self.dm.side}"
        MM_iklimbRt = f"MM_{self.dm.mdl_nm}_{ik_tgt_nm}Ik_limbRtCtrl_{self.dm.unique_id}_{self.dm.side}"
        BM_ik = f"BM_{self.dm.mdl_nm}_{ik_tgt_nm}Ik_limbRtBlend_{self.dm.unique_id}_{self.dm.side}"
        utils.cr_node_if_not_exists(1, 'multMatrix', MM_ikBase)
        utils.cr_node_if_not_exists(1, 'multMatrix', MM_iklimbRt)
        utils.cr_node_if_not_exists(1, 'blendMatrix', BM_ik, 
                                    {"target[0].scaleWeight":0, 
                                     "target[0].shearWeight":0})
        
        # MM_Base
        utils.set_transformation_matrix(list(self.dm.ik_pos_dict.values())[-1], list(self.dm.ik_rot_dict.values())[-1], f"{MM_ikBase}{utils.Plg.mtx_ins[0]}")         
        utils.connect_attr(f"{inputs_grp}.base_mtx", f"{MM_ikBase}{utils.Plg.mtx_ins[1]}")        
            # Setting Rotation is involved!
        # MM_iklimbRt
        tgt_local_object = f"temp_loc_{ik_ctrl_pv}"
        cmds.spaceLocator(n=tgt_local_object)
        cmds.xform(tgt_local_object, t=self.dm.ik_pos_dict[ik_ctrl_pv], ws=1)
        cmds.xform(tgt_local_object, rotation=self.dm.ik_rot_dict[ik_ctrl_pv], ws=1)
        cmds.parent(tgt_local_object, limbRt_ctrl)
        get_local_matrix = cmds.getAttr(f"{tgt_local_object}.matrix")

        cmds.setAttr(f"{MM_iklimbRt}{utils.Plg.mtx_ins[0]}", *get_local_matrix, type="matrix")    
        utils.connect_attr(f"{limbRt_ctrl}{utils.Plg.wld_mtx_plg}", f"{MM_iklimbRt}{utils.Plg.mtx_ins[1]}")
        cmds.delete(tgt_local_object)
        
        # BM_ik
        utils.connect_attr(f"{MM_ikBase}{utils.Plg.mtx_sum_plg}", f"{BM_ik}{utils.Plg.inp_mtx_plg}")
        utils.connect_attr(f"{MM_iklimbRt}{utils.Plg.mtx_sum_plg}", f"{BM_ik}{utils.Plg.target_mtx[0]}")
        utils.connect_attr(f"{ik_ctrl_pv}.{follow_attr}", f"{BM_ik}.target[0].translateWeight")
        utils.connect_attr(f"{ik_ctrl_pv}.{follow_attr}", f"{BM_ik}.target[0].rotateWeight")
        utils.connect_attr(f"{BM_ik}{utils.Plg.out_mtx_plg}", f"{ik_ctrl_pv}{utils.Plg.opm_plg}")


    def return_external_ik_control(self, hook_mtx_plg):
        ''' grp_Outputs_spine_0_M.mtx_spine_jnt_skn_bottom '''
        print(f"hook_mtx_plg = `{hook_mtx_plg}`")
        # `grp_Outputs_root_0_M.mtx_root_ctrl_fk_COG`

        grp_name = hook_mtx_plg.split('.')[0]
        
        # mtx_root_ctrl_fk_COG
        # mtx_spine_jnt_skn_bottom
        mdl_name = grp_name.split('_')[2]
        unique_id = grp_name.split('_')[3]
        side = grp_name.split('_')[4]

        atr_name = hook_mtx_plg.split('.')[-1]
        obj = atr_name.split('_')[-3] # ctrl/jnt
        typ = atr_name.split('_')[-2] # fk/ik/skn
        name = atr_name.split('_')[-1] # COG/top

        control_name = f"{obj}_{typ}_{mdl_name}_{name}_{unique_id}_{side}"
        print(f" ** ext_control_name = `{control_name}`")
        if cmds.objExists(control_name):
            return control_name
        else:
            return None

    
    class cls_PolveVectorControlSetup():
        def __init__(self, data_manager, inputs_grp, pv_jnt, target_index, ik_ctrl_list, ik_ctrl_grp, ctrl_external):
            self.dm:module_data_manager.ModuleDataManager = data_manager 
            ik_ctrl_pv = self.wire_pv_control(inputs_grp, target_index, ik_ctrl_list, ctrl_external)
            self.wire_pv_reference_curve(ik_ctrl_pv, pv_jnt, ik_ctrl_grp)
            
    
        def wire_pv_control(self, inputs_grp, target_index, ik_ctrl_list, ctrl_external):
            '''
            Call the functions that ultimatly creates the utility nodes 
            that drive the rig setup for the pole vector  control. 
            '''            
            # initialise lists to track blend matrix connections.
            attr_connections = []
            blend_targets = []
            
            # get the names. 
            ik_ctrl_pv = self._get_pv_control_name(ik_ctrl_list, target_index)
            ik_ctrl_end = self._get_end_ik_control_name(ik_ctrl_list)  
            if ctrl_external is not None:
                ext_fol_nm = self._external_hook_name(ctrl_external)    

            # Create & set the attribute on the pv control for follow options.
            if ctrl_external is not None: # add this atr first for visual use. 
                self._external_attribute(ext_fol_nm, ik_ctrl_pv, attr_connections)
            self._ikEnd_attribute(ik_ctrl_end, ik_ctrl_pv, attr_connections)
            
            # Create the multMatrix setup.           
            MM_pvBase = self._base_multMatrix_setup(inputs_grp, target_index)
            MM_pvEndIk = self._ikEnd_multMatrix_setup(ik_ctrl_pv, ik_ctrl_end, blend_targets)
            if ctrl_external is not None:
                self._external_multMatrix_setup(inputs_grp, ik_ctrl_pv, ext_fol_nm, 
                                                ctrl_external, blend_targets)
            
            # Create & wire the blendMatrix setup
            self._blendMatrix_setup(
                ctrl_external, MM_pvBase, ik_ctrl_pv, attr_connections, blend_targets
                )
            
            return ik_ctrl_pv
                
        
        def wire_pv_reference_curve(self, ik_ctrl_pv, pv_jnt, ik_ctrl_grp):
            '''
            # Description:
                Create and wire up an unselectable reference curve from the 
                pv joint to the ctrl_elbow 
            # Args:
            # Returns: N/A
            '''
            print("running `wire_pv_reference_curve()`")
            # build control
            ref_curve = f"crv_ik_{self.dm.mdl_nm}_ref_{self.dm.unique_id}_{self.dm.side}"
            cmds.curve(n=ref_curve, d=1, 
                    p=[(0, 0, 0), (0, 0, 3)], 
                    k=[0, 1])
            cmds.parent(ref_curve, ik_ctrl_grp)
            cmds.setAttr(f"{ref_curve}{utils.Plg.ovrride_plg}", 1)
            cmds.setAttr(f"{ref_curve}{utils.Plg.dispTyp_plg}", 2)
            
            ref_curve_shape = cmds.listRelatives(ref_curve, s=1)[0]

            # cr util nodes
            pmm_ctrl = f"PMM_Crv0_{self.dm.mdl_nm}_{ik_ctrl_pv}_{self.dm.unique_id}_{self.dm.side}"
            pmm_jnt = f"PMM_Crv1_{self.dm.mdl_nm}_{pv_jnt}_{self.dm.unique_id}_{self.dm.side}"
            utils.cr_node_if_not_exists(1, 'pointMatrixMult', pmm_ctrl)
            utils.cr_node_if_not_exists(1, 'pointMatrixMult', pmm_jnt)
            
            utils.connect_attr(f"{ik_ctrl_pv}{utils.Plg.wld_mtx_plg}", f"{pmm_ctrl}{utils.Plg.inMtx_plg}")
            utils.connect_attr(f"{pv_jnt}{utils.Plg.wld_mtx_plg}", f"{pmm_jnt}{utils.Plg.inMtx_plg}")
            utils.connect_attr(f"{pmm_ctrl}{utils.Plg.output_plg}", f"{ref_curve_shape}.controlPoints[0]")
            utils.connect_attr(f"{pmm_jnt}{utils.Plg.output_plg}", f"{ref_curve_shape}.controlPoints[1]")

          
        def _get_pv_control_name(self, ik_ctrl_list, target_index):
            ik_ctrl_pv = ik_ctrl_list[target_index]
            return ik_ctrl_pv
        
            
        def _get_end_ik_control_name(self, ik_ctrl_list):
            ik_ctrl_end = ik_ctrl_list[-1]
            return ik_ctrl_end
        
        
        def _external_hook_name(self, ctrl_external):
            ext_fol_split = ctrl_external.split('_')[2:-2]
            ext_fol_nm = "_".join(ext_fol_split)
            print(f"ext ctrl name = {ctrl_external}")
            print(f"pv ext_fol_nm = `{ext_fol_nm}`")
            
            return ext_fol_nm
                
          
        def _ikEnd_attribute(self, ik_ctrl_end, ik_ctrl_pv, attr_connections):
            '''
            Create the attribute name and add it to the pv control.
            '''
            end_fol_atr = f"Follow_ik_{ik_ctrl_end.split('_')[-3]}"
            utils.add_locked_attrib(ik_ctrl_pv, ["Follows"])
            utils.add_float_attrib(ik_ctrl_pv, [end_fol_atr], [0.0, 1.0], True)
            
            attr_connections.append((end_fol_atr, 1))
            
        
        def _external_attribute(self, ext_fol_nm, ik_ctrl_pv, attr_connections):
            '''
            Create the attribute name and add it to the pv control.
            '''
            ext_fol_atr = f"Follow_{ext_fol_nm}"
            utils.add_locked_attrib(ik_ctrl_pv, ["Follows"])
            utils.add_float_attrib(ik_ctrl_pv, [ext_fol_atr], [0.0, 1.0], True)
            
            attr_connections.append((ext_fol_atr, 0))
        

        def _base_multMatrix_setup(self, inputs_grp, target_index):
            '''
            Ceate the module's input group base multMatrix node & wire/ 
            it's incoming plugs. 
            '''
            MM_pvBase = f"MM_ikPv_{self.dm.mdl_nm}_base_{self.dm.unique_id}_{self.dm.side}"
            utils.cr_node_if_not_exists(1, 'multMatrix', MM_pvBase)
            
            utils.set_transformation_matrix(
                list(self.dm.ik_pos_dict.values())[target_index], 
                list(self.dm.ik_rot_dict.values())[target_index], 
                f"{MM_pvBase}{utils.Plg.mtx_ins[0]}"
                )         
            utils.connect_attr(
                f"{inputs_grp}.base_mtx", 
                f"{MM_pvBase}{utils.Plg.mtx_ins[1]}"
                )
            
            return MM_pvBase

        
        def _ikEnd_multMatrix_setup(self, ik_ctrl_pv, ik_ctrl_end, blend_targets):
            '''
            Ceate the end ik control multMatrix node & wire it's incoming
            plugs. 
            '''
            MM_pvEndIk = f"MM_ikPv_{self.dm.mdl_nm}_EndIkCtrl_{self.dm.unique_id}_{self.dm.side}"
            utils.cr_node_if_not_exists(1, 'multMatrix', MM_pvEndIk)
            
            pvEnd_local_object = f"temp_loc_pvEnd{ik_ctrl_pv}"
            cmds.spaceLocator(n=pvEnd_local_object)
            cmds.xform(pvEnd_local_object, t=self.dm.ik_pos_dict[ik_ctrl_pv], ws=1)
            cmds.xform(pvEnd_local_object, rotation=self.dm.ik_rot_dict[ik_ctrl_pv], ws=1)
            cmds.parent(pvEnd_local_object, ik_ctrl_end)
            get_End_local_matrix = cmds.getAttr(f"{pvEnd_local_object}.matrix")
            cmds.setAttr(f"{MM_pvEndIk}{utils.Plg.mtx_ins[0]}", *get_End_local_matrix, type="matrix")    
            utils.connect_attr(f"{ik_ctrl_end}{utils.Plg.wld_mtx_plg}", f"{MM_pvEndIk}{utils.Plg.mtx_ins[1]}")
            cmds.delete(pvEnd_local_object)
            
            blend_targets.append((MM_pvEndIk, 1))
            
            return MM_pvEndIk
        
        
        def _external_multMatrix_setup(self, inputs_grp, ik_ctrl_pv, 
                                                   ext_fol_nm, ctrl_external, 
                                                   blend_targets):
            '''
            Ceate the end external hook multMatrix node & wire it's incoming
            plugs.
            ''' 
            # cr external follow matrix node
            MM_pvExternal = f"MM_ikPv_{self.dm.mdl_nm}_{ext_fol_nm}Hook_{self.dm.unique_id}_{self.dm.side}"
            utils.cr_node_if_not_exists(1, 'multMatrix', MM_pvExternal)
            
            # setup external matrix
            pvExt_local_object = f"temp_loc_Ext{ik_ctrl_pv}"
            cmds.spaceLocator(n=pvExt_local_object)
            cmds.xform(pvExt_local_object, t=self.dm.ik_pos_dict[ik_ctrl_pv], ws=1)
            cmds.xform(pvExt_local_object, rotation=self.dm.ik_rot_dict[ik_ctrl_pv], ws=1)
            cmds.parent(pvExt_local_object, ctrl_external)
            get_Ext_local_matrix = cmds.getAttr(f"{pvExt_local_object}{utils.Plg.wld_mtx_plg}")
            cmds.setAttr(f"{MM_pvExternal}{utils.Plg.mtx_ins[0]}", *get_Ext_local_matrix, type="matrix") 
            utils.connect_attr(f"{inputs_grp}.hook_mtx", f"{MM_pvExternal}{utils.Plg.mtx_ins[1]}")
            cmds.delete(pvExt_local_object)
            
            # Add external follow to blend targets
            blend_targets.append((MM_pvExternal, 0))
            
            return MM_pvExternal
        
        
        def _blendMatrix_setup(self, 
                        ctrl_external, MM_pvBase, ik_ctrl_pv, 
                        attr_connections, blend_targets):
            '''
            Create & wire the blendMatrix setup:
                - External hook's mtx in tartet[0], weight wire to external atr. 
                - ikEnd control's mtx in tartet[1], weight wire to ikEnd atr. 
                (There only needs to be a single blendmatrix node for maya 
                2022 etc. It's jsut the attributes on the node that are 
                being used that are swapped) 
            '''
            BM_pv = f"BM_ikPv_{self.dm.mdl_nm}_blend_{self.dm.unique_id}_{self.dm.side}"
            utils.cr_node_if_not_exists(
                1, 
                'blendMatrix', 
                BM_pv, 
                {
                "target[0].scaleWeight":0, 
                "target[0].shearWeight":0,
                "target[1].scaleWeight":0, 
                "target[1].shearWeight":0
                })
            
            # setup blend matrix connections
            utils.connect_attr(
                f"{MM_pvBase}{utils.Plg.mtx_sum_plg}", 
                f"{BM_pv}{utils.Plg.inp_mtx_plg}"
                )
            
            # connect all blend targets
            for mm_node, target_index in blend_targets:
                utils.connect_attr(
                    f"{mm_node}{utils.Plg.mtx_sum_plg}", 
                    f"{BM_pv}{utils.Plg.target_mtx[target_index]}"
                )
            
            # connect all attrib weights
            for attr_name, target_index in attr_connections:
                utils.connect_attr(
                    f"{ik_ctrl_pv}.{attr_name}", 
                    f"{BM_pv}.target[{target_index}].weight"
                )
            
            # alter the weights of the blend node's target[0] to handle external follow's exclusion.
            if ctrl_external is None:
                cmds.setAttr(f"{BM_pv}.target[0].weight", 0)
            
            # Connect the BM output to the pv control's opm   
            utils.connect_attr(
                f"{BM_pv}{utils.Plg.out_mtx_plg}", 
                f"{ik_ctrl_pv}{utils.Plg.opm_plg}"
                )


    # shaper operations
    def organise_ctrl_shaper_list(self, unorganised_shaper_ctrl_list):
        '''
        # Description:
            Gather each control into variables to make sure i'm working on the right 
            control becuase the order is unorganised beforehand.
            Organised order: 'shaper_main', 'shaper_upper', 'shaper_mid', 'shaper_lower'
        # Arguments:
            unorganised_shaper_ctrl_list (list) Contains 4 shaper contol names. (unorganied)
        # Returns:
            organised_shaper_ctrl_list (list) Contains 4 shaper contol names. (organied)
        '''
        for shaper in unorganised_shaper_ctrl_list:
            if "main" in shaper:
                shaper_main = shaper
            elif "upper" in shaper:
                shaper_upper = shaper
            elif "middle" in shaper:
                shaper_mid = shaper
            elif "lower" in shaper:
                shaper_lower = shaper
        organised_shaper_ctrl_list = [shaper_main, shaper_upper, shaper_mid, shaper_lower]

        return organised_shaper_ctrl_list


    def wire_shaper_ctrls(self, shaper_ctrl_list, logic_jnt_list, shaper_plug, shaper_ctrl_grp):
        '''
        # Description:
            Wire the connections for all shaper controls so they are positioned. 
            'shaper_main' control drives all other shaper controls. Positons are 
            all sorted with matrix's and DO NOT need pos or rot data for them.
        # Arguments:
            shaper_ctrl_list (list) Contains 4 shaper contol names. (organied)
            logic_jnt_list (list): list of arm logic joints. 
            shaper_plug (plug): 'shaper_visibility' control attribute plug for consitancy.
            shaper_ctrl_grp (string): Name of shaper ctrl grp.
        # Returns: N/A
        '''
        shp_obj_opm_upper = logic_jnt_list[0]
        shp_obj_opm_mid = logic_jnt_list[1]
        shp_obj_opm_lower = logic_jnt_list[2]

        shaper_main, shaper_upper, shaper_mid, shaper_lower = shaper_ctrl_list

        # > shaper_main.opm
        mm_shaper_main = f"MM_{shaper_main}"
        utils.cr_node_if_not_exists(1, 'multMatrix', mm_shaper_main)
        utils.connect_attr(f"{shp_obj_opm_mid}{utils.Plg.wld_mtx_plg}", f"{mm_shaper_main}{utils.Plg.mtx_ins[1]}")
        utils.connect_attr(f"{mm_shaper_main}{utils.Plg.mtx_sum_plg}", f"{shaper_main}{utils.Plg.opm_plg}")
        
        # > shaper_middle.opm
        mm_shaper_mid = f"MM_{shaper_mid}"
        utils.cr_node_if_not_exists(1, 'multMatrix', mm_shaper_mid)
        utils.connect_attr(f"{shaper_main}{utils.Plg.wld_mtx_plg}", f"{mm_shaper_mid}{utils.Plg.mtx_ins[1]}")
        utils.connect_attr(f"{mm_shaper_mid}{utils.Plg.mtx_sum_plg}", f"{shaper_mid}{utils.Plg.opm_plg}")

        # > shaper_upper.opm
        bm_shaper_upper = f"BM_{shaper_upper}"
        am_shaper_upper = f"AM_{shaper_upper}"
        utils.cr_node_if_not_exists(0, 'blendMatrix', bm_shaper_upper, 
                                    {
                                    f"target[0].scaleWeight":0,
                                    f"target[0].shearWeight":0,
                                    f"target[0].rotateWeight":0,
                                    f"target[0].translateWeight":1
                                    })
        cmds.setAttr(f"{bm_shaper_upper}.target[0].weight", 0.5)
                
        utils.cr_node_if_not_exists(0, 'aimMatrix', am_shaper_upper)
            
            # ik_hip.opm > bm_shaper_upper.inputMatrix plug
        utils.connect_attr(f"{shp_obj_opm_upper}{utils.Plg.wld_mtx_plg}", f"{bm_shaper_upper}{utils.Plg.inp_mtx_plg}")
            # shaper_main.opm > bm_shaper_upper.target[0].targetMatrix plug
        utils.connect_attr(f"{shaper_main}{utils.Plg.wld_mtx_plg}", f"{bm_shaper_upper}{utils.Plg.target_mtx[0]}")
            # bm_shaper_upper.outputMatrix > am_shaper_upper.inputMatrix plug
        utils.connect_attr(f"{bm_shaper_upper}{utils.Plg.out_mtx_plg}", f"{am_shaper_upper}{utils.Plg.inp_mtx_plg}")
            # shaper_main.opm > am_shaper_upper.primaryTargetMatrix plug
        utils.connect_attr(f"{shaper_main}{utils.Plg.wld_mtx_plg}", f"{am_shaper_upper}.primaryTargetMatrix")
            # am_shaper_upper.outputMatrix > shaper_upper.opm
        utils.connect_attr(f"{am_shaper_upper}{utils.Plg.out_mtx_plg}", f"{shaper_upper}{utils.Plg.opm_plg}")

        # > shaper_lower.opm
        bm_shaper_lower = f"BM_{shaper_lower}"
        am_shaper_lower = f"AM_{shaper_lower}"
        utils.cr_node_if_not_exists(0, 'blendMatrix', bm_shaper_lower,
                                    {
                                    f"target[0].scaleWeight":0,
                                    f"target[0].shearWeight":0,
                                    f"target[0].rotateWeight":0,
                                    f"target[0].translateWeight":0.5
                                    })
        cmds.setAttr(f"{bm_shaper_lower}.target[0].weight", 0.5)
        
        utils.cr_node_if_not_exists(0, 'aimMatrix', am_shaper_lower, {"primaryInputAxisX":-1})
            # ik_hip.opm > bm_shaper_lower.inputMatrix plug
        utils.connect_attr(f"{shaper_main}{utils.Plg.wld_mtx_plg}", f"{bm_shaper_lower}{utils.Plg.inp_mtx_plg}")
            # shaper_main.opm > bm_shaper_lower.target[0].targetMatrix plug
        utils.connect_attr(f"{shp_obj_opm_lower}{utils.Plg.wld_mtx_plg}", f"{bm_shaper_lower}{utils.Plg.target_mtx[0]}")
            # bm_shaper_lower.outputMatrix > am_shaper_lower.inputMatrix plug
        utils.connect_attr(f"{bm_shaper_lower}{utils.Plg.out_mtx_plg}", f"{am_shaper_lower}{utils.Plg.inp_mtx_plg}")
            # shaper_main.opm > am_shaper_lower.primaryTargetMatrix plug
        utils.connect_attr(f"{shaper_main}{utils.Plg.wld_mtx_plg}", f"{am_shaper_lower}.primaryTargetMatrix")
            # am_shaper_lower.outputMatrix > shaper_lower.opm
        utils.connect_attr(f"{am_shaper_lower}{utils.Plg.out_mtx_plg}", f"{shaper_lower}{utils.Plg.opm_plg}")

        # wire the visibility attr on ctrl_setting
        utils.connect_attr(shaper_plug, f"{shaper_ctrl_grp}{utils.Plg.vis_plg}")
        ''' TEMP below'''
        # cmds.setAttr(shaper_plug, 1)
        

    # twist operations
    def cr_twist_ik_spline(self, logic_grp, upp_jnt_chain, low_jnt_chain, upper_curve, lower_curve):
        '''
        # Description: 
            - Twist skin joints & Curves must be positioned first beforehand. 
            - Create IK spline handle for upper & lower joints w/ curves
        # Arguments:
        # Returns:
            hdl_upper_name (string): name of upper spring solver ik handle 
            hdl_lower_name (string): name of lower spring solver ik handle
        '''
        # upper curve ik spline handle
        hdl_upper_name = f"hdl_{self.dm.mdl_nm}_upper_{self.dm.unique_id}_{self.dm.side}"
        hdl_lower_name = f"hdl_{self.dm.mdl_nm}_lower_{self.dm.unique_id}_{self.dm.side}"
        cmds.ikHandle( n=hdl_upper_name, sol="ikSplineSolver", c=upper_curve, sj=upp_jnt_chain[0], ee=upp_jnt_chain[-1], ccv=False, pcv=False)
        cmds.ikHandle( n=hdl_lower_name, sol="ikSplineSolver", c=lower_curve, sj=low_jnt_chain[0], ee=low_jnt_chain[-1], ccv=False, pcv=False)
        
        cmds.parent(hdl_upper_name, hdl_lower_name, logic_grp)

        return hdl_upper_name, hdl_lower_name


    def wire_parent_skn_twist_joint_matrix(self, upp_jnt_chain, low_jnt_chain, upper_driver, lower_driver, skel_pos_dict, skel_rot_dict):
        '''
        # Description:
            The parent of each joint chain (Upper/Lower) has driven OPM.
            - Upper prnt driven by 'arm root control' 
            - lower prnt driven by 'jnt logic elbow' 
        # Arguments:
            
        # Returns: N/A
        '''
        jnt_skn_upp_parent = upp_jnt_chain[0]
        jnt_skn_low_parent = low_jnt_chain[0]
        mm_skn_upp_parent = f"mm_{jnt_skn_upp_parent}"
        mm_skn_low_parent = f"mm_{jnt_skn_low_parent}"
        utils.cr_node_if_not_exists(1, 'multMatrix', mm_skn_upp_parent)
        utils.cr_node_if_not_exists(1, 'multMatrix', mm_skn_low_parent)
        
        utils.clean_opm(jnt_skn_upp_parent)
        utils.clean_opm(jnt_skn_low_parent)

        # wire upper
            # > mm_skn_upp_parent
        utils.set_transformation_matrix(list(skel_pos_dict.values())[0], list(skel_rot_dict.values())[0], f"{mm_skn_upp_parent}{utils.Plg.mtx_ins[0]}")
        utils.connect_attr(f"{upper_driver}{utils.Plg.wld_mtx_plg}", f"{mm_skn_upp_parent}{utils.Plg.mtx_ins[1]}")
            # > jnt_skn_upp_parent
        utils.connect_attr(f"{mm_skn_upp_parent}{utils.Plg.mtx_sum_plg}", f"{jnt_skn_upp_parent}{utils.Plg.opm_plg}")
        
        # wire lower
            # > mm_skn_low_parent
        utils.set_transformation_matrix(list(skel_pos_dict.values())[1], [0.0, 0.0, 0.0], f"{mm_skn_low_parent}{utils.Plg.mtx_ins[0]}")
        utils.connect_attr(f"{lower_driver}{utils.Plg.wld_mtx_plg}", f"{mm_skn_low_parent}{utils.Plg.mtx_ins[1]}")
            # > jnt_skn_low_parent
        utils.connect_attr(f"{mm_skn_low_parent}{utils.Plg.mtx_sum_plg}", f"{jnt_skn_low_parent}{utils.Plg.opm_plg}")

    
    # twist operations
    def cr_logic_curves(self, pref, start_pos, end_pos):
        '''
        # Description:
            Creates a perfectly straight 3-degrees curve between two positions 
            ( by evenly spacing the intermediate control verts ). To be used for 
            twisting & bending.
        # Arguments:
            pref (string): The name of this logic curve [upper/lower]
        # Returns:
            logic_curve (string): The logic curve created. 
        '''
        # 
        # start_pos = [20.283844, 152.207993, -2.557748]
        # end_pos = [52.076378, 152.208282, -7.538624]
        logic_curve = f"crv_{self.dm.mdl_nm}_{pref}_{self.dm.unique_id}_{self.dm.side}"
        crv, cv_intermediate_pos_ls = utils.cr_straight_cubic_curve(logic_curve, start_pos, end_pos)
        cmds.select(cl=1)

        return logic_curve, cv_intermediate_pos_ls
    

    def cr_skn_twist_joint_chain(self, twist_name, logic_curve, joint_to_match, sao):
        '''
        TO DO: Test wether the twist joints should always be 6 or the number I calcualte?
        # Description:
           Creates a basic desired joint chain, naming, NO position data. Use 
           distance to provide a reasonable number of joints to put there, they 
           must be an even number!
           The chain will always be a straight chain, it's position is determined 
           by the 'ctrl_ik_bipedArm_shoulder_0_L'.  
           Naming convention = jnt_skn_bipedArm_upper#/lower#_0_L
        # Arguments:
            twist_name (string): Name of the twist chain (upper#/lower#).
            logic_curve (string): name of the logic curve.
            sao (string): joint orient 'secondaryAxisOrient'.
        # Returns:
            jnt_chain_ls (list): The list of joints within the chain.
        
        * Below is how to automate the number of twist joints. 
        * Standard is 6 for.

        # need the number of joints. 
            # need the front & end position for the chain to span across.
            # cr temp locators, positon them there, & calculate the distance between them. 
            # distance/6 = number of joints(number MUST be EVEN , so round to the best one.)
        temp_start_locator = f"loc_{twist_name}_start_pos_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        temp_end_locator = f"loc_{twist_name}_end_pos_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        cmds.spaceLocator(n=temp_start_locator)
        cmds.spaceLocator(n=temp_end_locator)
        cmds.xform(temp_start_locator, t=start_pos, ws=True)
        cmds.xform(temp_end_locator, t=end_pos, ws=True)

        # cr distance between node & wire the locators!
        db_node = f"DB_{twist_name}_distance_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        divide_node = f"DIV_{twist_name}_output_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        utils.cr_node_if_not_exists(1, "distanceBetween", db_node)
        utils.cr_node_if_not_exists(1, "divide", divide_node, {"input2":6})
        utils.connect_attr(f"{temp_start_locator}{utils.Plg.wld_mtx_plg}", f"{db_node}{utils.Plg.inMatrixs[1]}")
        utils.connect_attr(f"{temp_end_locator}{utils.Plg.wld_mtx_plg}", f"{db_node}{utils.Plg.inMatrixs[2]}")
        utils.connect_attr(f"{db_node}{utils.Plg.distance_plg}", f"{divide_node}.input1")
        
        # get the raw number from the calculation.
        raw_number = cmds.getAttr(f"{divide_node}.output")
        print(f"Twist {twist_name}: raw_number = {raw_number}")
        
        # Now delete the temp data
        cmds.delete(temp_start_locator, temp_end_locator, db_node, divide_node)

        # jnt_num = utils.round_to_even(raw_number)
        '''
        jnt_num = 6
        print(f"Twist {twist_name}: jnt_num = {jnt_num}")

        jnt_chain_ls = []
        u_dict = {}
        prevJnt = ""
        rootJnt = "" # used for orientation in future maybe....
        for x in range(0, jnt_num):
            cmds.select(cl=1)
            jnt_nm = f"jnt_skn_{self.dm.mdl_nm}_{twist_name}{x}_{self.dm.unique_id}_{self.dm.side}"
            newJnts = cmds.joint(n=jnt_nm)
            jnt_chain_ls.append(jnt_nm)

            moPath = cmds.pathAnimation( newJnts, c=logic_curve, fractionMode=1 )
            cmds.cutKey( moPath + ".u", time=() )
            cmds.setAttr((moPath + ".u"), x * (1.0/(jnt_num-1)))
            u = cmds.getAttr(moPath + ".u")
            u_dict[newJnts] = u
            cmds.delete( newJnts + ".tx", icn=1 )
            cmds.delete( newJnts + ".ty", icn=1 )
            cmds.delete( newJnts + ".tz", icn=1 )
            cmds.delete(moPath)
            
            if x == 0:
                prevJnt = newJnts
                rootJnt = newJnts
                continue
            cmds.parent(newJnts, prevJnt)
            prevJnt = newJnts
            cmds.makeIdentity(jnt_nm, a=1, t=0, r=1, s=0, n=0, pn=1)
        
        # Orient the joints!
        cmds.joint(rootJnt, e=1, oj='xyz', secondaryAxisOrient=sao, ch=1, zso=1 )
        cmds.joint(newJnts, e=1, oj='none', ch=1, zso=1)
        cmds.select(cl=1)

        # match the root of the twist joints to the logic joints! (so twist jnts orientation match)
        cmds.matchTransform(jnt_chain_ls[0], joint_to_match, pos=0, rot=1, scl=0)
        cmds.makeIdentity(jnt_chain_ls[0], a=1, t=0, r=1, s=0, n=0, pn=1)

        return jnt_chain_ls


    def wire_rotations_on_twist_joints(self, ctrl_limb_root, upper_twist_driver, lower_twist_driver, end_twist_driver, hdl_upper, hdl_lower):
        '''
        # Description:
            Twisting of the upper & lower skn joint chains are driven by their 
            ik handle's .twist attribute.
            - Upper handle twisting is driven by `upper_twist_driver` & `lower_twist_driver`  
            - lower handle twisting is driven by `lower_twist_driver` & `end_twist_driver`
        # Arguments:
            ctrl_limb_root (string): Limb root control of the module. 
            upper_twist_driver (string): Object (usually joint) drives the twist 
                                         rotation of the first half of the upper
                                         joints.
            lower_twist_driver (string): Object (usually joint) drives the twist 
                                         rotation of the first half of lower twist 
                                         joints & second lalf of the upper joints.
            end_twist_driver (string): Object (usually joint) drives the twist 
                                         rotation of the second half of lower twist 
                                         joints.
            hdl_upper (string): Upper twist joint chain ikHandle .
            hdl_lower (string): Lower twist joint chain ikHandle .
        # Returns:
            hdl_upper_name (string): name of upper spring solver ik handle 
            hdl_lower_name (string): name of lower spring solver ik handle
        '''
        # upper_twist_driver = logic_jnt_list[0]
        # lower_twist_driver = logic_jnt_list[1]

        # upper 7 utility nodes
        im_upp_fk_twist = f"IM_twist_fkNonRoll_{hdl_upper}"
        mm_upp_fk_twist = f"MM_twist_fkNonRoll_{hdl_upper}"
        dm_upp_fk_twist = f"DM_twist_fkNonRoll_{hdl_upper}"
        quatToEuler_upp_fk_twist = f"QTE_twist_fkNonRoll_{hdl_upper}"
        mm_upp_twist = f"MM_twist_NonRoll_{hdl_upper}"
        dm_upp_twist = f"DM_twist_NonRoll_{hdl_upper}"
        quatToEuler_upp_twist = f"QTE_twist_NonRoll_{hdl_upper}"
        fm_upp_twist = f"FM_jntTwistValue_add_{hdl_upper}"

        utils.cr_node_if_not_exists(1, 'inverseMatrix', im_upp_fk_twist)
        utils.cr_node_if_not_exists(1, 'multMatrix', mm_upp_fk_twist)
        utils.cr_node_if_not_exists(1, 'decomposeMatrix', dm_upp_fk_twist)
        utils.cr_node_if_not_exists(1, 'quatToEuler', quatToEuler_upp_fk_twist)
        utils.cr_node_if_not_exists(1, 'multMatrix', mm_upp_twist)
        utils.cr_node_if_not_exists(1, 'decomposeMatrix', dm_upp_twist)
        utils.cr_node_if_not_exists(1, 'quatToEuler', quatToEuler_upp_twist)
        utils.cr_node_if_not_exists(1, 'floatMath', fm_upp_twist, {"operation":0})

        # temp locator ( to compare 'upper_twist_driver' with its own initial rotation state inverted. )
        temp_loc_upper = f"loc_temp_upper_{ctrl_limb_root.replace('ctrl_', 'loc_')}"
        cmds.spaceLocator(n=temp_loc_upper)
        cmds.matchTransform(temp_loc_upper, upper_twist_driver, pos=1, scl=0, rot=1)
        cmds.parent(temp_loc_upper, ctrl_limb_root)
        get_matrix = cmds.getAttr(f"{temp_loc_upper}.matrix")
        cmds.setAttr(f"{im_upp_fk_twist}{utils.Plg.inp_mtx_plg}", *get_matrix, type="matrix")

        # wire Upper 
            # fk_nonRoll
            # > mm_upp_fk_twist
        utils.connect_attr(f"{upper_twist_driver}{utils.Plg.wld_mtx_plg}", f"{mm_upp_fk_twist}{utils.Plg.mtx_ins[0]}")
        utils.connect_attr(f"{im_upp_fk_twist}{utils.Plg.out_mtx_plg}", f"{mm_upp_fk_twist}{utils.Plg.mtx_ins[1]}")
            # > dm_upp_fk_twist
        utils.connect_attr(f"{mm_upp_fk_twist}{utils.Plg.mtx_sum_plg}", f"{dm_upp_fk_twist}{utils.Plg.inp_mtx_plg}")
            # > quatToEuler_upp_fk_twist
        utils.connect_attr(f"{dm_upp_fk_twist}.outputQuatX", f"{quatToEuler_upp_fk_twist}.inputQuatX")
        utils.connect_attr(f"{dm_upp_fk_twist}.outputQuatW", f"{quatToEuler_upp_fk_twist}.inputQuatW")
            # nonRoll
            # > mm_upp_twist
        utils.connect_attr(f"{lower_twist_driver}{utils.Plg.wld_mtx_plg}", f"{mm_upp_twist}{utils.Plg.mtx_ins[0]}")
        utils.connect_attr(f"{upper_twist_driver}{utils.Plg.wld_inv_mtx_plg}", f"{mm_upp_twist}{utils.Plg.mtx_ins[1]}")
            # > dm_upp_twist
        utils.connect_attr(f"{mm_upp_twist}{utils.Plg.mtx_sum_plg}", f"{dm_upp_twist}{utils.Plg.inp_mtx_plg}")
            # > quatToEuler_upp_twist
        utils.connect_attr(f"{dm_upp_twist}.outputQuatX", f"{quatToEuler_upp_twist}.inputQuatX")
        utils.connect_attr(f"{dm_upp_twist}.outputQuatW", f"{quatToEuler_upp_twist}.inputQuatW")
            # > fm_upp_twist
        utils.connect_attr(f"{quatToEuler_upp_fk_twist}.outputRotateX", f"{fm_upp_twist}{utils.Plg.flt_A}")
        utils.connect_attr(f"{quatToEuler_upp_twist}.outputRotateX", f"{fm_upp_twist}{utils.Plg.flt_B}")
            # > hdl_upper.twist
        utils.connect_attr(f"{fm_upp_twist}{utils.Plg.out_flt}", f"{hdl_upper}.twist")
        cmds.delete(temp_loc_upper)

        # lower 3 utility nodes
        # im_low_twis = f"IM_twist_NonRoll_{hdl_lower}"
        mm_low_twist = f"MM_twist_NonRoll_{hdl_lower}"
        # pm_low_twist = f"PMtx_twist_NonRoll_{hdl_lower}"
        dm_low_twist = f"DM_twist_NonRoll_{hdl_lower}"
        quatToEuler_low_twist = f"QTE_twist_NonRoll_{hdl_lower}"

        utils.cr_node_if_not_exists(1, 'multMatrix', mm_low_twist)
        # utils.cr_node_if_not_exists(1, 'inverseMatrix', im_low_twis)
        utils.cr_node_if_not_exists(1, 'decomposeMatrix', dm_low_twist)
        utils.cr_node_if_not_exists(1, 'quatToEuler', quatToEuler_low_twist)

        # temp locator ( to compare 'upper_twist_driver' with its own initial rotation state inverted. )
        # temp_loc_lower = f"loc_temp_lower_{ctrl_limb_root.replace('ctrl_', 'loc_')}"
        # cmds.spaceLocator(n=temp_loc_lower)
        # cmds.matchTransform(temp_loc_lower, end_twist_driver, pos=1, scl=0, rot=1)
        # cmds.parent(temp_loc_lower, ctrl_limb_root)
        # get_matrix = cmds.getAttr(f"{temp_loc_lower}.matrix")
        # cmds.setAttr(f"{im_low_twis}{utils.Plg.inp_mtx_plg}", *get_matrix, type="matrix")

        # wire lower 
            # > mm_low_twist
        utils.connect_attr(f"{end_twist_driver}{utils.Plg.wld_mtx_plg}", f"{mm_low_twist}{utils.Plg.mtx_ins[0]}")
        utils.connect_attr(f"{lower_twist_driver}{utils.Plg.wld_inv_mtx_plg}", f"{mm_low_twist}{utils.Plg.mtx_ins[1]}")

            # > dm_low_twist
        utils.connect_attr(f"{mm_low_twist}{utils.Plg.mtx_sum_plg}", f"{dm_low_twist}{utils.Plg.inp_mtx_plg}")
            # > quatToEuler_upp_twist
        utils.connect_attr(f"{dm_low_twist}.outputQuatX", f"{quatToEuler_low_twist}.inputQuatX")
        utils.connect_attr(f"{dm_low_twist}.outputQuatW", f"{quatToEuler_low_twist}.inputQuatW")
            # > hdl_lower.twist
        utils.connect_attr(f"{quatToEuler_low_twist}.outputRotateX", f"{hdl_lower}.twist")
        # cmds.delete(temp_loc_lower)


    # Phase 3 - Finalising ( Phase 2 - Module-specific class functions in 'System[ModuleName]' )
    def group_jnts_skn(self, joint_grp, skn_item_ls, skn_jnt_chain_ls):
        '''
        # Description:
            Creates joint group for this module.
        # Arguments:
            skn_start_end_ls (list): skin start and end oints.
            skn_jnt_chain (list): list of skin joint chain.
        # Returns:
            joint_grp (string): Joint group.
        '''
        # joint_grp = f"grp_joints_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        if cmds.objExists(joint_grp):
            utils.cr_node_if_not_exists(0, "transform", joint_grp)
            if skn_item_ls is not []:
                for skn in skn_item_ls:
                    cmds.parent(skn, joint_grp)
            if skn_jnt_chain_ls is not []:
                for skn in skn_jnt_chain_ls: 
                    cmds.parent(skn[0], joint_grp)
            cmds.select(cl=1)

        # return joint_grp
    

    def group_logic_elements(self, logic_grp, logic_jnt_list, logic_hdl, logic_curve_list):
        '''
        # Description:
            Creates logic group for this module.
        # Arguments:
            logic_jnt_list (list): logic joints.
            logic_hdl (string): Logic ik handle.
            logic_curve_list (list): twist logic curves list.
        # Returns:
            logic_grp (string): logic group.
        '''
        # logic_grp = f"grp_logic_{self.dm.mdl_nm}_{self.dm.unique_id}_{self.dm.side}"
        if cmds.objExists(logic_grp):
            utils.cr_node_if_not_exists(0, "transform", logic_grp)
            cmds.parent(logic_jnt_list[0], logic_hdl, logic_grp)
            for crv in logic_curve_list: 
                cmds.parent(crv, logic_grp)


    def output_group_setup(self, output_hook_atr_list):
        '''
        # Description:
            Iterate through the two lists:
                Connects the object to attributes on this module's output group 
                so another module's inpout group can have incoming plugs to allow
                it to follow!
        # Args:
            mdl_output_grp (str): Name of this module's output group
            object_name_ls (list): Name of object that is what matrix data is 
                                    coming from for this attribute on the output 
                                    grp(could be derived from the dict...)
            output_hook_atr_list (list): Name of the corresponding matrix 
                                        atttribute to connect to that exists on 
                                        the output grp.
        # Returns: N/A
        # Future updates:
            Problem -> Handle the attrib names on the Input & Output grps in a way that can be shared between the other modules.
            Solution -> Store this data in the database & access it from there when neccessary by encoding it in a dictionary!
        '''



        # for obj_name, mtx_obj_name in zip(object_name_ls, output_hook_atr_list): # _top_mtx
        #     MM_output_top = f"MM_output_{obj_name}"
        #         # cr the MM nodes
        #     utils.cr_node_if_not_exists(1, 'multMatrix', MM_output_top)
        #     top_inverse_mtx = cmds.getAttr(f"{obj_name}{utils.Plg.wld_inv_mtx_plg}")
        #         # > MM's
        #     cmds.setAttr(f"{MM_output_top}{utils.Plg.mtx_ins[0]}", *top_inverse_mtx, type="matrix")
        #     utils.connect_attr(f"{obj_name}{utils.Plg.wld_mtx_plg}", f"{MM_output_top}{utils.Plg.mtx_ins[1]}")
        #         # > mdl_output_grp.mtx_obj_name
        #     utils.connect_attr(f"{MM_output_top}{utils.Plg.mtx_sum_plg}", f"{mdl_output_grp}.mtx_{self.dm.mdl_nm}_{mtx_obj_name}")


        for output_hook_atr in output_hook_atr_list: # _top_mtx
            obj_name = utils.return_output_hook_object(output_hook_atr)
            output_hook_mtx_plg = utils.return_module_output_hook_plug(
                                output_hook_atr, 
                                self.dm.mdl_nm, 
                                self.dm.unique_id, 
                                self.dm.side
                                )
            
            MM_output_top = f"MM_output_{obj_name}"
                # cr the MM nodes
            utils.cr_node_if_not_exists(1, 'multMatrix', MM_output_top)
            top_inverse_mtx = cmds.getAttr(f"{obj_name}{utils.Plg.wld_inv_mtx_plg}")
                # > MM's
            cmds.setAttr(f"{MM_output_top}{utils.Plg.mtx_ins[0]}", *top_inverse_mtx, type="matrix")
            utils.connect_attr(f"{obj_name}{utils.Plg.wld_mtx_plg}", f"{MM_output_top}{utils.Plg.mtx_ins[1]}")
                # > mdl_output_grp.mtx_obj_name
            utils.connect_attr(f"{MM_output_top}{utils.Plg.mtx_sum_plg}", output_hook_mtx_plg)


    def group_module(self, module_name, unique_id, side, input_grp, output_grp, ctrl_grp=None, joint_grp=None, logic_grp=None):
            '''
            # Description: 
                Coordinates the hierarchy of all elements included in a module 
                and setup the hierarchy into a single grp node. 
            # Args: N/A
            # Returns: N/A
            '''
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