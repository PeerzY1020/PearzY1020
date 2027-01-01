import unittest,csv,json,tempfile,itertools
import numpy as np
from pathlib import Path
from build import ROOT,OUT,P,experiment,optical,samples,measure
from quality import charts,capability,crossed,response
from analyze_csv import read_groups
from tools.analyze_secom import analyze as analyze_secom

def rows(name):
    with (OUT/name).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))

class Quality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=json.loads((OUT/'summary.json').read_text(encoding='utf8'))
        cls.b=cls.doc['batches']
        cls.good=read_groups(OUT/'after.csv','cure_read_um')
    def test_csv_duplicate_column_is_ambiguous(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'input.csv'
            path.write_text('case,group,within,value,value\n' + ''.join(
                f'{i},{i//5+1},{i%5+1},1,2\n' for i in range(130)), encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                read_groups(path, 'value')

    def test_run_boundaries_and_center_ties(self):
        x = np.tile([-2., -1., 0., 1., 2.], (55, 1))
        x[25:33] += 1
        x[34:44] += 1
        x[44:53] -= 1
        self.assertEqual(charts(x, 25)['flags'], [
            dict(group=i, rule='9同侧') for i in (43, 44, 53)])

    def test_upstream_provenance(self):
        import hashlib
        origin = json.loads((ROOT/'input/origin.json').read_text(encoding='utf8'))
        self.assertEqual(self.doc['source'], origin)
        self.assertIn(origin['source'], (ROOT/'index.html').read_text(encoding='utf8'))
        self.assertEqual(hashlib.sha256((ROOT/origin['source']).read_bytes()).hexdigest(),
                         origin['sha256'])

    def test_01_reconstruction(self):
        raw=np.loadtxt(ROOT/'input/residuals.csv',delimiter=',',skiprows=1)
        self.assertEqual(len(raw),1000)
        np.testing.assert_allclose(optical([0,0,0,0],raw[:,1:4])-P['fixed_loss_db'],raw[:,4],rtol=0,atol=5.1e-9)
    def test_design(self):
        e=rows('doe.csv')
        self.assertEqual(len(e),324)
        groups=np.bincount([int(r['cell']) for r in e])[1:]
        self.assertTrue((groups==4).all() and len(groups)==81)
        self.assertEqual([int(r['order']) for r in e],list(range(1,325)))
    def test_independent_fit(self):
        e=rows('doe.csv')
        data=np.array([[float(r[k]) for k in ['A_um','B_um','C_mrad','D_um','observed_db']] for r in e])
        a,b,c,d,y=data.T
        X=np.column_stack([np.ones(len(y)),a,b,c,d,a*a,b*b,c*c,d*d,a*b,a*c,a*d,b*c,b*d,c*d])
        fit=X@np.linalg.lstsq(X,y,rcond=None)[0]
        np.testing.assert_allclose(fit,self.doc['doe']['fitted'],atol=1e-10,rtol=0)
        total=np.sum((y-y.mean())**2)
        m=self.doc['doe']['diagnostics']
        self.assertAlmostEqual(total,m['model_ss']+m['lof_ss']+m['pure_ss'])
        self.assertEqual(m['df'],m['lof_df']+m['pure_df'])
    def test_holm(self):
        terms=self.doc['doe']['terms']
        self.assertTrue(all(r['p']<=r['holm']<=1 for r in terms))
        self.assertEqual({r['term'] for r in terms if r['holm']<.05},{'A','C','D','A²','B²','C²','D²','A×C','A×D','C×D'})
    def test_compensation(self):
        self.assertAlmostEqual(optical([-.35,0,0,.35]),P['fixed_loss_db'])
        self.assertAlmostEqual(experiment()['candidate'][0],-.35)
    def test_pairing(self):
        a,b=rows('before.csv'),rows('after.csv')
        self.assertEqual([r['case'] for r in a],[r['case'] for r in b])
        self.assertEqual(len(a),500)
        self.assertEqual([sum(float(r['observed_db'])>.2 for r in x) for x in (a,b)],[333,0])
        self.assertTrue(set(r['case'] for r in a).isdisjoint(r['case'] for r in rows('fix.csv')))
    def test_gauge(self):
        for k in ['loss','cure']:
            a=rows('grr_'+k+'.csv')
            self.assertEqual(len(set((r['part'],r['operator'],r['round']) for r in a)),90)
            self.assertAlmostEqual(np.var([float(r['reading']) for r in a])*90,sum(self.doc['msa'][k]['ss']))
            self.assertTrue(self.doc['msa'][k]['ok'])
    def test_frozen_limits(self):
        self.assertEqual(self.b['fix']['cure']['bounds'],self.b['fault']['cure']['bounds'])
        s=self.b['fault']['cure']
        self.assertEqual(s['flags'][0]['group'],61)
        self.assertIsNone(s['index'])
        self.assertEqual(s['reject'],200)
    def test_intervention(self):
        a,b=rows('fault.csv'),rows('fix.csv')
        self.assertEqual(a[:300],b[:300])
        for i,j in zip(a[300:],b[300:]):
            self.assertAlmostEqual(float(i['D_um'])-float(j['D_um']),.85)
            for key in ['A_um','B_um','C_mrad','case']:self.assertEqual(i[key],j[key])
        self.assertEqual(self.doc['check']['fault_ng'],96)
        self.assertEqual(self.doc['check']['fix_ng'],0)
    def test_bilateral(self):
        s=capability(self.good,50,.05,.65,True)
        std=np.mean(np.ptp(self.good,axis=1))/2.326
        self.assertAlmostEqual(s['index'],min(.65-self.good.mean(),self.good.mean()-.05)/3/std)
        self.assertAlmostEqual(s['index'],1.54975,places=4)
    def test_unilateral(self):
        s=capability(self.good,50,None,.65,True)
        self.assertEqual(s['label'],'Cpu')
        self.assertAlmostEqual(s['index'],(.65-self.good.mean())/(3*s['sigma']))
    def test_reject_specs(self):
        for l,u in [(1,.65),(.5,.5),(None,None),(0,np.nan)]:
            self.assertIsNone(capability(self.good,50,l,u,True)['index'])
    def test_reject_msa(self):
        self.assertIsNone(capability(self.good,50,.05,.65,False)['index'])
    def test_reject_constant(self):
        self.assertIsNone(capability(np.ones((60,5)),30,0,2,True)['index'])
        for reps in (3,4):
            u=np.array(list(itertools.product((-1,0,1),repeat=4))*reps,dtype=float)
            for c in (5.0,0.1):
                with self.assertRaises(ValueError):
                    response(u,np.full(len(u),c))
    def test_zero_pure_error_with_lack_of_fit_is_not_p_one(self):
        for reps,base,scale in ((4,5.0,1.0),(3,0.1,1.0),(4,5.0,1e-8)):
            u=np.array(list(itertools.product((-1,0,1),repeat=4))*reps,dtype=float)
            y=base+scale*u[:,0]*u[:,1]*u[:,2]
            _,table,diag,_=response(u,y)
            self.assertEqual(diag['pure_ss'],0.0)
            self.assertGreater(diag['lof_ss'],0.0)
            self.assertAlmostEqual(diag['r2'],0.0)
            self.assertIsNone(diag['lof_f'])
            self.assertIsNone(diag['lof_p'])
            self.assertIn('非零失拟',diag['lof_note'])
            self.assertTrue(all(r['share']==0.0 for r in table))
    def test_exact_fit_and_degenerate_diagnostics_are_safe_json(self):
        u=np.array(list(itertools.product((-1,0,1),repeat=4))*4,dtype=float)
        for y in (5.0+u[:,0], u[:,3], 5.0+u[:,0]+u[:,1]**2):
            _,table,diag,_=response(u,y)
            self.assertEqual(diag['sse'],0.0)
            self.assertIsNone(diag['model_f'])
            self.assertIsNone(diag['model_p'])
            self.assertTrue(all(r['holm'] is None for r in table))
            self.assertEqual([r['term'] for r in table if r['holm'] is not None and r['holm']<0.05],[])
            json.dumps(diag,allow_nan=False)
        _,table_deg,diag_deg,_=response(u,np.tile([-1.0,1.0],162))
        self.assertIsNone(diag_deg['spread_p'])
        json.dumps(diag_deg,allow_nan=False)
        app_src=(ROOT/'app.js').read_text(encoding='utf8')
        self.assertIn('t.holm!=null&&t.holm<P.alpha',app_src)
        self.assertIn("t.holm==null?'不可检验'",app_src)
        import shutil,subprocess
        if shutil.which('node'):
            _,t_d,d_d,_=response(u,u[:,3])
            doc=json.loads((OUT/'summary.json').read_text(encoding='utf8'))
            doc['doe']['terms']=t_d
            doc['doe']['diagnostics']=d_d
            notes=json.loads((OUT/'notes.json').read_text(encoding='utf8'))
            secom=json.loads((ROOT/'input/external/secom_screen_summary.json').read_text(encoding='utf8'))
            js_code=(
                "const vm=require('node:vm');\n"
                "const D="+json.dumps(doc,allow_nan=False)+";\n"
                "const T="+json.dumps(notes,allow_nan=False)+";\n"
                "const S="+json.dumps(secom,allow_nan=False)+";\n"
                "const stub=()=>({innerHTML:'',textContent:'',classList:{toggle(){},contains(){return false}},setAttribute(){},style:{},value:''});\n"
                "const ctx={D,T,S,document:{getElementById:stub,body:stub()},location:{hash:'#doe'},addEventListener(){},setInterval(){},clearInterval(){},Number,Math,Array,Object,String,Boolean,JSON,RegExp};\n"
                "vm.createContext(ctx);\n"
                "vm.runInContext("+json.dumps(app_src.split("document.addEventListener('click'")[0])+",ctx);\n"
                "process.stdout.write(vm.runInContext('doe()',ctx));\n"
            )
            proc=subprocess.run(['node','-'],input=js_code,capture_output=True,text=True,encoding='utf-8',check=True)
            rendered=proc.stdout
            self.assertIn('0<i>/ 14</i>',rendered)
            self.assertNotIn('>显著<',rendered)
            self.assertNotIn('平方项显著',rendered)
            self.assertEqual(rendered.count('<td>不可检验</td>'),42)
    def test_reject_dependency(self):
        s=capability(np.sort(self.good.ravel()).reshape(-1,5),50,.05,.65,True)
        self.assertIn('序列相关',s['reasons'])
        self.assertIsNone(s['index'])
    def test_reject_distribution(self):
        a,b=[self.b[k]['loss'] for k in ['before','after']]
        self.assertEqual(a['reasons'],['偏离正态'])
        self.assertIsNone(a['index'])
        self.assertIsNone(b['index'])
        self.assertEqual(len(b['flags']),7)
    def test_reject_data(self):
        for a in (self.good[:24],self.good[:,:4],self.good*np.nan):
            with self.assertRaises(ValueError):charts(a,50)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'test.csv'
            p.write_text('case,group,within,value\n1,1,1,2\n1,1,2,3',encoding='utf8')
            with self.assertRaisesRegex(ValueError,'Duplicate'):read_groups(p,'value')
    def test_risk(self):
        self.assertEqual(len(rows('8d.csv')),8)
        for r in rows('pfmea.csv'): self.assertEqual(int(r['RPN']),int(r['S'])*int(r['O'])*int(r['D']))
    def test_artifacts(self):
        html=(ROOT/'index.html').read_text(encoding='utf8')
        self.assertNotIn('@@',html)
        self.assertIn((OUT/'summary.json').read_text(encoding='utf8'),html)
        self.assertIn((ROOT/'input/external/secom_screen_summary.json').read_text(encoding='utf8'),html)

class SecomScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary=analyze_secom()
    def test_external_data_dimensions_and_labels(self):
        self.assertEqual((self.summary['rows'],self.summary['features']),(1567,590))
        self.assertEqual(self.summary['labels'],{'fail_1':104,'pass_-1':1463})
    def test_direction_from_raw_labels(self):
        # Ground truth: SECOM names file lists 104 failures (+1).
        data=ROOT/'input/external/secom'
        y=np.loadtxt(data/'secom_labels.data',usecols=0,dtype=int)
        x=np.loadtxt(data/'secom.data')
        self.assertEqual((y==1).sum(),104)
        self.assertEqual((y==-1).sum(),1463)
        a,b=np.nanmean(x[y==1],axis=0),np.nanmean(x[y==-1],axis=0)
        with (ROOT/'input/external/secom_feature_screen.csv').open(encoding='utf-8-sig') as f:
            rows=sorted(csv.DictReader(f),key=lambda r:int(r['feature']))
        for key,expected in [('fail_mean',a),('pass_mean',b),('fail_minus_pass',a-b)]:
            np.testing.assert_allclose([float(r[key]) for r in rows],expected,atol=1e-9)
        self.assertAlmostEqual(float(rows[59]['pooled_effect_size']),0.6318883617,places=8)
    def test_fdr_adjusted_screen_outputs(self):
        self.assertEqual(self.summary['welch_q_below_0_05'],23)
        self.assertEqual(self.summary['missingness_q_below_0_05'],0)
        with (ROOT/'input/external/secom_feature_screen.csv').open(encoding='utf-8-sig',newline='') as f:
            screened=list(csv.DictReader(f))
        self.assertEqual(len(screened),590)
        self.assertTrue(all(0<=float(r['welch_q'])<=1 and 0<=float(r['missingness_q'])<=1 for r in screened))
        self.assertEqual(len(self.summary['top_effect_features']),10)
        for item in self.summary['top_effect_features']:
            self.assertLess(item['welch_q'],0.05)
            self.assertLessEqual(item['missing_rate'],0.5)

if __name__=='__main__':unittest.main(verbosity=2)

