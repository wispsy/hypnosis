import asyncio
import importlib.util
import unittest
from hypnosis.tools import ToolExecutor,ToolPolicy,ToolRequest
from hypnosis.runtime import RunControl

AVAILABLE=all(importlib.util.find_spec(name) for name in ('function_sequence','hidden_moves'))
TEXT={'type':'object','properties':{'text':{'type':'string'}},'required':['text'],'additionalProperties':False}


@unittest.skipUnless(AVAILABLE,'optional composite tools profile')
class CompositeToolTests(unittest.IsolatedAsyncioTestCase):
    def selected(self,first,second=None):
        from function_sequence import Input,Pipeline,Ref,Step
        from hidden_moves import Moves
        from hidden_moves.adapters import CapabilityCatalog
        from hidden_moves.adapters.function_sequence import CapabilityResolver,learn_composite
        moves=Moves();moves.learn(first,name='first')
        steps=[Step('a','first',{'text':Input('text')})];names=['first']
        if second is not None:
            moves.learn(second,name='second');names.append('second')
            steps.append(Step('b','second',{'text':Ref('a')}))
        inner=Pipeline('inner',version='1',steps=tuple(steps),outputs={'text':Ref(steps[-1].id)}).bind(CapabilityResolver(CapabilityCatalog(moves,names),version='v1'),resolver_version='v1')
        learn_composite(moves,inner,name='text.compose',input_schema=TEXT,output_schema=TEXT)
        return CapabilityCatalog(moves,['text.compose'])

    async def test_top_level_calls_and_descendant_steps_have_separate_accounting(self):
        effects=[]
        def first(text:str)->str:effects.append('first');return text.lower()
        def second(text:str)->str:effects.append('second');return text+'!'
        runner=ToolExecutor(self.selected(first,second),ToolPolicy(('text.compose',),max_calls=1,max_composition_steps=2))
        result=await runner.invoke(ToolRequest('one','text.compose',{'text':'PRIVATE'}))
        self.assertEqual((result.status,result.value,result.operation_steps,runner.calls),('completed',{'text':'private!'},2,1))
        self.assertNotIn('PRIVATE',str(result.receipt()))
        self.assertNotIn('value',result.receipt())
        denied=await runner.invoke(ToolRequest('outside','first',{'text':'outside'}))
        self.assertEqual((denied.status,denied.effect),('denied','not_started'))
        limited=await runner.invoke(ToolRequest('two','text.compose',{'text':'again'}))
        self.assertEqual(limited.code,'call_budget')
        self.assertEqual(effects,['first','second'])

    async def test_sync_worker_inherits_tighter_policy_inside_an_outer_scope(self):
        from function_sequence import execution_scope
        effects=[]
        def first(text:str)->str:effects.append('first');return text
        def second(text:str)->str:effects.append('second');return text
        runner=ToolExecutor(self.selected(first,second),ToolPolicy(('text.compose',),max_composition_steps=1))
        with execution_scope(max_steps=8) as outer:
            result=await runner.invoke(ToolRequest('limited','text.compose',{'text':'x'}))
            self.assertEqual(outer.used_steps,1)
        self.assertEqual((result.status,result.code,result.effect,result.operation_steps),('limited','composition_budget','uncertain',1))
        self.assertEqual(effects,['first'])

    async def test_async_composite_cancellation_propagates_and_settles(self):
        entered=asyncio.Event()
        async def wait(text:str)->str:
            entered.set();await asyncio.Event().wait();return text
        control=RunControl()
        runner=ToolExecutor(self.selected(wait),ToolPolicy(('text.compose',)))
        pending=asyncio.create_task(runner.invoke(ToolRequest('cancel','text.compose',{'text':'x'}),control=control))
        await entered.wait();control.cancel()
        result=await pending
        self.assertEqual((result.status,result.effect,result.operation_steps),('canceled','uncertain',1))
