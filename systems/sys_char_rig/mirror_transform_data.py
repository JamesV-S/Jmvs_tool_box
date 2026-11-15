
import importlib
import maya.cmds as cmds
import maya.api.OpenMaya as om
from utils import (
    utils
)

importlib.reload(utils)

class M():
    def __init__(self, pos_dict, rot_dict, target_side, skip_rotate=False):
        '''
        Mirror translation & rotation xform data by turning them into 
        Matricies, mirroring the matrix, and converting the matricies 
        back into translation & rotation xform data.
        
        Args:
            :param target_id (str): prefix of the source side.
            :param skip_rotate (Bool): Choose to NOT mirror rotation 
             values.
        '''
        self.pos_dict = pos_dict
        self.rot_dict = rot_dict
        self.target_side = target_side
        self.skip_rotate = skip_rotate
        
    
    
    def _get_mtx_dict(self, pos_dict, rot_dict):
        '''
        pos & rot dict for a number of guides aka items, 
        example:
        Clavicle, Shoulder, Elbow, Wrist. 
        Each one has a list of xfm data (pos or rot)
        1. need to turn each into a matrix using both the pos & rot. 
        '''
        # 1.
        # Iterate through the pos & rot dictionary's. 
        mtx_dict = {}
        for (key_pos, val_pos), (key_rot, val_rot) in zip(pos_dict.items(), rot_dict.items()):
            source_mtx = utils.trs_to_matrix(val_pos, val_rot)
            mtx_dict[key_pos] = source_mtx
        
        print(f"<> mtx_dict: {mtx_dict}")
        '''
        {
        'clavicle': [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 3.9705319404602006, 230.650634765625, 2.762230157852166, 1.0], 
        'shoulder': [0.6009521641492153, -0.7937944399046932, 0.0935247752243697, 0.0, 0.7843527682091895, 0.6081861451697123, 0.12206698090059806, 0.0, -0.15377656325642033, 1.2559397966072083e-15, 0.9881056464736168, 0.0, 28.9705319404602, 230.650634765625, 2.762230157852166, 1.0], 
        'elbow': [0.5171743476809235, -0.6620644769981787, 0.5424032839114632, 0.0, 0.7411778021302584, 0.6633596462359415, 0.10300216199228968, 0.0, -0.42800252304182806, 0.34874719789964564, 0.8337800862499505, 0.0, 53.69795846939088, 197.98831176757807, 6.61050152778626, 1.0], 
        'wrist': [0.5171743476809235, -0.6620644769981787, 0.5424032839114632, 0.0, 0.7411778021302584, 0.6633596462359415, 0.10300216199228968, 0.0, -0.42800252304182806, 0.34874719789964564, 0.8337800862499505, 0.0, 76.10134363174441, 169.30845642089832, 30.106774568557817, 1.0]
        }
        '''
        return mtx_dict


    def _mirror_mtx_dict(self, mtx_dict):
        '''
        2. need to mirror each matrix item in the given dict.
        3. Convert the Mirrored matricies into translation & rotation 
            dicts
        '''
        # mirror_axis = utils.MIRRORAXIS.X_MATRIX
        mirror_list = [-1.0, 0.0,  0.0,  0.0,
                        0.0, 1.0,  0.0,  0.0,
                        0.0, 0.0,  1.0,  0.0,
                        0.0, 0.0,  0.0,  1.0]
        
        # convert the mirror list itno an MMatrix object
        mirror_mtx = om.MMatrix(mirror_list)
        
        m_pos_dict = {}
        m_rot_dict = {}
        for key, mtx in mtx_dict.items():
            # Multiply as MMatrix objects
            mirrored_mtx = om.MMatrix(mtx) * mirror_mtx
            
            # convert the matrix's to pos & rot lists. 
            m_pos, m_rot = utils.matrix_to_trs(mirrored_mtx)
            m_pos_dict[key] = m_pos
            m_rot_dict[key] = m_rot
        
        # print(f" <> m_pos_dict = {m_pos_dict}")
        # print(f" <> m_rot_dict = {m_rot_dict}")

        return m_pos_dict, m_rot_dict
    

    def mirror_matrix(self):
        '''            
        Mirror component translation(pos) & rotation(rot) data by turning 
        it's values into matricies and after being mirriored, turn this 
        new data back into translation & rotation dictionary's. 
        Args:
            :param src_object (str): Source skl control.
            :param tgt_object (str): Target skl control.
        '''
        mtx_dict = self._get_mtx_dict(self.pos_dict, self.rot_dict)
        m_pos_dict, m_rot_dict = self._mirror_mtx_dict(mtx_dict)
 
        if self.skip_rotate == True:
            return m_pos_dict, self.rot_dict
        else:
            return m_pos_dict, m_rot_dict
