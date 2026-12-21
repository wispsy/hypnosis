from dataclasses import replace
import asyncio
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import subprocess
import sys
from threading import Event

AVAILABLE=all(importlib.util.find_spec(name) for name in ('thoughtformula','backpack_store','function_sequence'))
if AVAILABLE:
    import thoughtformula
    AVAILABLE=hasattr(thoughtformula,'TrainingConfig')


@unittest.skipUnless(AVAILABLE,'optional training profile is not installed')
class TrainingJobTests(unittest.TestCase):
    def fixture(self,directory):
        from hypnosis.data import Source,DataLimits,prepare_corpus
        from thoughtform.recipes import HERO
        corpus=Path(directory)/'corpus'
        prepare_corpus([Source('internal-v1','recipe')],corpus,
            limits=DataLimits(documents_per_source=80,max_documents=80))
        recipe=replace(HERO,width=8,layers=1,heads=2,kv_heads=1,hidden=12,lora_rank=2)
        return corpus,recipe

    def test_parent_child_lineage_installed_receipts_and_no_stage_replay(self):
        from hypnosis.training import JobConfig,run_job
        from hypnosis.records import RunLedger,TrainingReceipt
        from thoughtform.artifacts import load_artifact
        with TemporaryDirectory() as directory:
            root=Path(directory);corpus,recipe=self.fixture(root)
            config=JobConfig('hero-fixture',max_steps=3,block_size=4,evaluation_sequences=1,max_seconds=30)
            events=[]
            result=run_job(corpus,root/'hero',config,recipe=recipe,observer=events.append)
            self.assertEqual(result['status'],'completed');self.assertEqual(result['training']['step'],3)
            count=len(events)
            self.assertEqual(run_job(corpus,root/'hero',config,recipe=recipe,observer=events.append),result)
            self.assertEqual(len(events),count)
            before=(root/'hero/model.tft').read_bytes()
            child=replace(recipe,model_id='hero-coding',role='coding',parent_model_id='hero')
            specialized=run_job(corpus,root/'coding',replace(config,run_id='coding-fixture',model_id='hero-coding',max_steps=2),
                recipe=child,parent_artifact=root/'hero/artifact.json')
            parent=load_artifact(root/'hero/artifact.json')
            self.assertEqual(specialized['parent_sha256'],parent.receipt['checkpoint']['sha256'])
            self.assertEqual(before,(root/'hero/model.tft').read_bytes())
            with RunLedger(root/'coding/receipts.sqlite') as ledger:
                self.assertEqual(ledger.recall(TrainingReceipt,'coding-fixture')[0].value.steps,2)

    def test_pause_requires_explicit_retry_and_retains_numerical_progress(self):
        from function_sequence import RecoveryRequiredError
        from hypnosis.training import JobConfig,run_job
        from thoughtformula import load_training_checkpoint
        with TemporaryDirectory() as directory:
            root=Path(directory);corpus,recipe=self.fixture(root)
            config=JobConfig('resume-fixture',max_steps=30,block_size=4,evaluation_sequences=1,max_seconds=30)
            stop=Event()
            def observe(value):
                if value['kind']=='step' and value['step']==25: stop.set()
            paused=run_job(corpus,root/'run',config,recipe=recipe,stop=stop.is_set,observer=observe)
            self.assertEqual(paused['status'],'paused')
            self.assertEqual(load_training_checkpoint(root/'run/latest.tft')[3].step,25)
            with self.assertRaises(RecoveryRequiredError): run_job(corpus,root/'run',config,recipe=recipe)
            result=run_job(corpus,root/'run',config,recipe=recipe,retry=True)
            self.assertEqual(result['training']['step'],30)
            with self.assertRaises(ValueError): run_job(corpus,root/'run',replace(config,max_steps=4),recipe=recipe)

    def test_passive_job_file_rejects_unknown_code_and_unbounded_settings(self):
        from hypnosis.training import JobConfig,load_job
        with TemporaryDirectory() as directory:
            path=Path(directory)/'job.json';path.write_text(json.dumps({'run_id':'fixture','callable':'os:system'}))
            with self.assertRaises(TypeError): load_job(path)
        for settings in ({'max_seconds':901},{'max_steps':True},{'shuffle':1}):
            with self.assertRaises((ValueError,TypeError)): JobConfig('fixture',**settings)

    def test_balanced_job_records_actual_source_consumption_and_domain_metrics(self):
        from hypnosis.training import JobConfig,run_job
        with TemporaryDirectory() as directory:
            root=Path(directory);corpus,recipe=self.fixture(root)
            result=run_job(corpus,root/'balanced',JobConfig('balanced-fixture',profile='balanced-v2',
                max_steps=3,max_sequences=20,block_size=4,evaluation_sequences=1),recipe=recipe)
            self.assertEqual(result['training']['consumed_sources']['windows'],{'internal-v1':3})
            self.assertEqual(sum(result['training']['consumed_sources']['tokens'].values()),result['training']['tokens'])
            self.assertIn('coding_heldout',result['evaluation'])
            self.assertIn('general_heldout',result['evaluation'])

    def test_warm_start_freezes_vocabulary_and_weights_and_preserves_reference_splits(self):
        from hypnosis.data import DataLimits, Source, prepare_corpus
        from hypnosis.data.corpus import group_split
        from hypnosis.data.sources import bind_source
        from hypnosis.training import JobConfig,run_job
        from thoughtform.artifacts import load_artifact

        with TemporaryDirectory() as directory:
            root=Path(directory);corpus,recipe=self.fixture(root)
            config=JobConfig('warm-parent',profile='balanced-v2',max_steps=2,max_sequences=20,
                             block_size=4,evaluation_sequences=1,checkpoint_interval=1)
            before=run_job(corpus,root/'parent',config,recipe=recipe)
            parent_path=root/'parent/artifact.json'
            original=(root/'parent/model.tft').read_bytes()
            parent=load_artifact(parent_path)
            vault=root/'python3_vault';(vault/'tutorials').mkdir(parents=True)
            limits=DataLimits(documents_per_source=80,max_documents=160)
            names=[f'topic-{index}' for index in range(20)
                   if group_split(f'python-vault-tutorials:tutorials/topic-{index}',limits.seed)=='train']
            (vault/f'tutorials/{names[0]}.md').write_text('# Lesson\n\nA function returns a value.\n')
            (vault/f'tutorials/{names[1]}.md').write_text('# Lesson\n\nNew symbol 🧪.\n',encoding='utf-8')
            selected=Source('python-vault-tutorials',str(vault))
            selected=replace(selected,fingerprint=bind_source(selected)['fingerprint'])
            changed=root/'changed'
            prepare_corpus([Source('internal-v1','recipe'),selected],changed,limits=limits)
            warm=replace(config,run_id='warm-child',max_steps=0)
            with self.assertRaisesRegex(ValueError,'changed approved corpus'):
                run_job(corpus,root/'same',warm,recipe=recipe,warm_start_artifact=parent_path,reference_corpus=corpus)
            with self.assertRaisesRegex(ValueError,'held-out samples'):
                run_job(changed,root/'missing',warm,recipe=recipe,warm_start_artifact=parent_path)
            result=run_job(changed,root/'warm',warm,recipe=recipe,warm_start_artifact=parent_path,reference_corpus=corpus)
            current=load_artifact(root/'warm/artifact.json')
            self.assertEqual(current.tokenizer.to_dict(),parent.tokenizer.to_dict())
            self.assertEqual(current.state.step,0)
            self.assertTrue(any(tensor.m is not None for tensor in parent.model.weights.values()))
            self.assertEqual({name:tuple(tensor.data) for name,tensor in current.model.weights.items()},
                             {name:tuple(tensor.data) for name,tensor in parent.model.weights.items()})
            self.assertTrue(all(tensor.m is None for tensor in current.model.weights.values()))
            self.assertEqual(result['warm_started_from_sha256'],before['training']['checkpoint_sha256'])
            self.assertEqual(result['reference_corpus_sha256'],before['corpus_sha256'])
            self.assertEqual(result['evaluation']['heldout'],before['evaluation']['heldout'])
            self.assertGreater(result['training']['selection']['documents_unknown'],0)
            self.assertEqual((root/'parent/model.tft').read_bytes(),original)
            continued=run_job(changed,root/'continued',replace(warm,run_id='continued-warm',max_steps=1),
                              recipe=recipe,continue_artifact=root/'warm/artifact.json',reference_corpus=corpus)
            self.assertEqual(continued['training']['step'],1)
            self.assertEqual(continued['reference_corpus_sha256'],before['corpus_sha256'])

            coding=replace(recipe,model_id='hero-coding',role='coding',parent_model_id='hero')
            coding_job=replace(config,model_id='hero-coding',run_id='coding-parent')
            run_job(corpus,root/'coding-parent',coding_job,recipe=coding,parent_artifact=parent_path)
            for origin, source in (('hero',parent_path),('hero-coding',root/'coding-parent/artifact.json')):
                with self.subTest(parent=origin):
                    previous=load_artifact(source)
                    destination=root/('warm-from-'+origin)
                    transition=replace(coding_job,run_id=destination.name,max_steps=0)
                    run_job(changed,destination,transition,recipe=coding,
                            warm_start_artifact=source,reference_corpus=corpus)
                    candidate=load_artifact(destination/'artifact.json')
                    self.assertEqual(candidate.recipe.parent_model_id,origin)
                    self.assertEqual(candidate.receipt['parent_sha256'],previous.receipt['checkpoint']['sha256'])
                    self.assertEqual(candidate.tokenizer.to_dict(),previous.tokenizer.to_dict())
                    self.assertEqual(candidate.state.step,0)
                    self.assertTrue(all(tensor.m is None for tensor in candidate.model.weights.values()))
                    resumed=run_job(changed,root/('resume-from-'+origin),
                        replace(transition,run_id='resume-from-'+origin,max_steps=1),recipe=coding,
                        continue_artifact=destination/'artifact.json',reference_corpus=corpus)
                    self.assertEqual(resumed['training']['step'],1)

    def test_real_training_progress_through_carets(self):
        from carets import KeyMsg
        from carets.testing import TestProgram
        from hypnosis.execution import job_progress
        from hypnosis.terminal import HarnessTerminal
        from hypnosis.training import JobConfig,run_job
        async def check(root,corpus,recipe):
            def job(emit,stop):
                return run_job(corpus,root/'terminal',JobConfig('terminal-fixture',max_steps=1,
                    block_size=4,evaluation_sequences=1,max_seconds=30),recipe=recipe,observer=emit,stop=stop)
            model=HarnessTerminal(lambda:job_progress(job))
            async with TestProgram(model) as app:
                model.program=app.program
                await app.send(KeyMsg('enter'))
                async def wait():
                    while model.status not in ('completed','failed'):
                        await asyncio.sleep(0.01)
                await asyncio.wait_for(wait(),10)
                self.assertEqual(model.status,'completed')
                self.assertIn('registered',model.output)
                await app.resize(22,5);app.assert_fits(22,5)
            self.assertTrue((root/'terminal/result.json').exists())
        with TemporaryDirectory() as directory:
            root=Path(directory);corpus,recipe=self.fixture(root)
            asyncio.run(check(root,corpus,recipe))

    def test_actual_prepare_and_train_commands_have_one_json_stdout_result(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);sources=root/'sources.json';settings=root/'config.json'
            sources.write_text(json.dumps([{'source_id':'internal-v1','path':'recipe'}]))
            settings.write_text(json.dumps({'run_id':'cli-fixture','max_steps':0,'evaluation_sequences':1}))
            command=[sys.executable,'-m','hypnosis']
            prepared=subprocess.run([*command,'prepare',str(sources),str(root/'corpus')],
                capture_output=True,text=True,timeout=30)
            self.assertEqual(prepared.returncode,0,prepared.stderr)
            self.assertEqual(json.loads(prepared.stdout)['status'],'completed')
            trained=subprocess.run([*command,'train',str(root/'corpus'),
                str(root/'run'),str(settings)],capture_output=True,text=True,timeout=30)
            self.assertEqual(trained.returncode,0,trained.stderr)
            self.assertEqual(json.loads(trained.stdout)['training']['step'],0)
            from hypnosis.pilot_results import collect_completed_job
            before=(root/'run/model.tft').read_bytes()
            report=collect_completed_job(root/'run',root/'corpus',settings)
            self.assertEqual(report,json.loads(trained.stdout))
            self.assertEqual(before,(root/'run/model.tft').read_bytes())
            # A durable report alone cannot authorize replay of uncertain effects.
            progress=root/'run/workflow.json';value=json.loads(progress.read_text())
            value['status']='paused';progress.write_text(json.dumps(value))
            with self.assertRaises(ValueError): collect_completed_job(root/'run',root/'corpus',settings)
