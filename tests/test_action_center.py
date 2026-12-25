import unittest
from common.action_center import action_rows, update_action
class ActionTests(unittest.TestCase):
    def test_identity_and_state(self):
        r={k:'x' for k in ('dashboard','finding','period_start','period_end','currency','providers','cost_basis','scope_and_assumptions','warehouse_revision','business_insight')}
        a=action_rows([r])[0]; self.assertEqual(a,action_rows([r])[0]); key=a['action_id']
        self.assertNotEqual(key,action_rows([dict(r, currency='USD')])[0]['action_id'])
        s=update_action({},key,'Open',' Team ','note'); s=update_action(s,key,'Resolved','Team','done')
        self.assertEqual(len(s[key]['history']),2); self.assertEqual(s[key]['owner'],'Team')
        with self.assertRaises(ValueError): update_action(s,key,'bad','','')
