from test_workflow import WorkflowAcceptance, Client

class RoleSwitchAcceptance(WorkflowAcceptance):
    def set_roles(self,admin,username,roles,operator=None):
        user=next(u for u in self.ok(admin,'/api/admin/users')['users'] if u['username']==username)
        fields={k:user[k] for k in ('username','full_name','role','department','employee_number')}
        result=admin.request('/api/admin/user/action',{'user_id':user['id'],'action':'update',**fields,'allowed_roles':roles,'operator':operator})
        return result,user
    def test_admin_switches_context_without_changing_owner_or_base_and_rotates_session(self):
        admin=self.client('admin');before=self.ok(admin,'/api/me')['user']
        old='; '.join(c.name+'='+c.value for c in admin.cookies)
        switched=self.ok(admin,'/api/profile/role',{'role':'executor_international'})['user']
        self.assertEqual(switched['id'],before['id']);self.assertEqual(switched['role'],'executor');self.assertEqual(switched['base_role'],'admin')
        self.assertEqual(switched['department'],'Xalqaro aloqalar bo‘limi')
        self.assertEqual(admin.request('/api/admin/users')[0],403)
        self.assertIsNone(self.ok(self.public,'/api/me')['user'])
        self.assertIsNone(self.public.request('/api/me',headers={'Cookie':old})[1]['user'])
        current=self.ok(admin,'/api/profile/role',{'role':'admin'})['user'];self.assertEqual(current['role'],'admin')
        self.assertEqual(admin.request('/api/admin/users')[0],200)
        self.assertEqual(admin.request('/api/profile/role',{'role':'manager','operator':1})[0],409)
        self.assertEqual(self.ok(admin,'/api/profile/role',{'role':'manager','operator':9})['user']['operator'],9)
        self.assertEqual(admin.request('/api/action',{'operator':1,'action':'call'})[0],403)
        self.ok(admin,'/api/profile/role',{'role':'admin'})
        audit=self.ok(admin,'/api/audit')['events'];self.assertTrue(any(e['action']=='role_switch' for e in audit))

    def test_head_can_only_use_granted_roles_and_never_admin(self):
        admin=self.client('admin');head=self.client('head')
        self.assertEqual(head.request('/api/profile/role',{'role':'director'})[0],403)
        result,user=self.set_roles(admin,'head',['head','executor_hr','director'])
        self.assertEqual(result[0],200)
        self.assertIsNone(self.ok(head,'/api/me')['user'])
        self.clients.pop('head');head=self.client('head')
        for role in ('admin','manager','executor_database'):
            self.assertEqual(head.request('/api/profile/role',{'role':role})[0],403)
        effective=self.ok(head,'/api/profile/role',{'role':'executor_hr'})['user']
        self.assertEqual(effective['department'],'Xodimlar bo‘limi');self.assertEqual(effective['base_role'],'head')
        self.assertEqual(head.request('/api/admin/users')[0],403)
        self.ok(head,'/api/profile/role',{'role':'director'});self.assertEqual(head.request('/api/report')[0],200)
        self.ok(head,'/api/profile/role',{'role':'head'})
        self.assertEqual(head.request('/api/admin/user/action',{'user_id':user['id'],'action':'update','role':'admin'})[0],403)
        self.set_roles(admin,'head',['head'])
        self.assertEqual(head.request('/api/profile/role',{'role':'director'})[0],401)

    def test_head_can_use_both_new_department_roles_after_assignment(self):
        admin = self.client('admin')
        departments = {
            'executor_internships': 'Talabalar amaliyoti bo‘limi',
            'executor_youth_affairs': 'Yoshlar bilan ishlash, ma’naviyat va ma’rifat bo‘limi',
        }
        result, _ = self.set_roles(admin, 'head', ['head', *departments])
        self.assertEqual(result[0], 200, result)
        head = self.client('head')
        for role, department in departments.items():
            user = self.ok(head, '/api/profile/role', {'role': role})['user']
            self.assertEqual(user['role'], 'executor')
            self.assertEqual(user['department'], department)
            self.assertEqual(head.request('/api/admin/users')[0], 403)

    def test_superadmin_can_create_and_use_custom_executor_role(self):
        admin = self.client('admin')
        manager = self.client('manager')
        name = 'Tadqiqot bo‘limi'
        self.assertEqual(manager.request('/api/admin/roles', {'name':name})[0], 403)
        roles = self.ok(admin,'/api/admin/roles',{'name':name})['role_departments']
        self.assertEqual(roles['executor_masters'], 'Magistratura bo‘limi')
        key = next(key for key, value in roles.items() if value == name)
        self.assertEqual(admin.request('/api/admin/roles', {'name':"TADQIQOT BO'LIMI"})[0], 409)
        staff = self.ok(admin,'/api/admin/user',{
            'username':'research_executor', 'full_name':'Research Executor',
            'role':'executor', 'department':name, 'allowed_roles':[key],
            'password':'Temporary-Dept-2026!',
        })['user']
        self.assertEqual(staff['allowed_roles'], [key])
        switched = self.ok(admin,'/api/profile/role',{'role':key})['user']
        self.assertEqual((switched['role'], switched['department']), ('executor', name))
        self.assertEqual(admin.request('/api/admin/roles', {'name':'Denied'})[0], 403)

    def test_grants_validation_manager_operator_and_normal_accounts(self):
        admin=self.client('admin')
        self.assertEqual(self.set_roles(admin,'head',['head','admin'])[0][0],403)
        self.assertEqual(self.set_roles(admin,'head',['head','manager'])[0][0],400)
        self.assertEqual(self.set_roles(admin,'head',['head','manager'],9)[0][0],200)
        head=self.client('head');self.assertEqual(self.ok(head,'/api/profile/role',{'role':'manager'})['user']['operator'],9)
        self.assertEqual(head.request('/api/action',{'operator':1,'action':'call'})[0],403)
        self.assertEqual(self.set_roles(admin,'executor',['executor','director'])[0][0],403)
        executor=self.client('executor');self.assertEqual(executor.request('/api/profile/role',{'role':'admin'})[0],403)
        self.assertEqual(executor.request('/api/profile/role',{'role':'head'})[0],403)

for _name in list(WorkflowAcceptance.__dict__):
    if _name.startswith('test_') and _name not in RoleSwitchAcceptance.__dict__:setattr(RoleSwitchAcceptance,_name,None)
del WorkflowAcceptance
