"""Selected capability authority and owned, bounded tool-call outcomes."""
import asyncio
from contextlib import aclosing
from contextvars import copy_context
from dataclasses import dataclass
import hashlib
import inspect
import json
import math
import time
from .execution import from_sync
from .records import _identifier
from .runtime import RunControl


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True,init=False)
class ToolRequest:
    id: str
    name: str
    arguments_json: str

    def __init__(self,id,name,arguments):
        from hidden_moves.adapters import validate_json_value
        _identifier(id)
        if type(name) is not str or not name or len(name)>256:raise ValueError('Use a bounded capability name')
        if type(arguments) is not dict:raise TypeError('Tool arguments require an object')
        value=validate_json_value({},arguments)
        raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)
        if len(raw.encode())>65536:raise ValueError('Tool arguments exceed the absolute input limit')
        object.__setattr__(self,'id',id);object.__setattr__(self,'name',name);object.__setattr__(self,'arguments_json',raw)

    @property
    def arguments(self):return json.loads(self.arguments_json)


@dataclass(frozen=True)
class ToolPolicy:
    allowed: tuple[str,...]
    max_calls: int = 32
    max_input_bytes: int = 16384
    max_output_bytes: int = 65536
    max_seconds: float = 30
    max_composition_steps: int = 256
    max_composition_depth: int = 16

    def __post_init__(self):
        if type(self.allowed) is not tuple or len(set(self.allowed))!=len(self.allowed) or len(self.allowed)>128 or any(type(n) is not str or not n or len(n)>256 for n in self.allowed):raise ValueError('Select explicit bounded distinct capability names')
        for value,maximum in ((self.max_calls,1000),(self.max_input_bytes,65536),(self.max_output_bytes,1024*1024)):
            if type(value) is not int or not 0<=value<=maximum:raise ValueError('Invalid tool budget')
        for value,maximum in ((self.max_composition_steps,1_000_000),(self.max_composition_depth,64)):
            if type(value) is not int or not 1<=value<=maximum:raise ValueError('Invalid composition budget')
        if type(self.max_seconds) not in (int,float) or not math.isfinite(self.max_seconds) or not 0<self.max_seconds<=3600:raise ValueError('Invalid time budget')


@dataclass(frozen=True)
class ToolOutcome:
    request_id: str
    name: str
    status: str
    code: str
    effect: str
    input_sha256: str
    output_sha256: str | None = None
    output_bytes: int = 0
    elapsed_seconds: float = 0
    operation_steps: int = 0
    value: object = None

    def receipt(self):
        return {key:getattr(self,key) for key in ('request_id','name','status','code','effect','input_sha256',
                'output_sha256','output_bytes','elapsed_seconds','operation_steps')}


class ToolExecutor:
    """One run's explicit authority. Catalog owns schemas, binding and dispatch.

    Async tools cooperate with cancellation. Synchronous tools run on an owned
    worker which is joined before returning, including after a deadline. A Python
    call cannot be forcibly killed; late/uncertain effects never authorize replay.
    """
    def __init__(self,catalog,policy,*,observer=None):
        if type(policy) is not ToolPolicy:raise TypeError('Use ToolPolicy')
        selected={d.name for d in catalog.definitions()}
        if not set(policy.allowed)<=selected:raise ValueError('Authority exceeds the selected catalog')
        if observer is not None and not callable(observer):raise TypeError('Tool observer must be callable')
        self.catalog,self.policy=catalog,policy;self.calls=0;self._started=None;self.last_receipt=None
        self.observer=observer;self.output_bytes=0;self.uncertain_effects=False

    async def invoke(self,request,*,control=None):
        from hidden_moves.adapters.errors import CapabilityArgumentError,CapabilityResultError
        from function_sequence import ExecutionLimitError, execution_scope
        if type(request) is not ToolRequest:raise TypeError('Use ToolRequest')
        control=control if control is not None else RunControl()
        if type(control) is not RunControl:raise TypeError('Use RunControl')
        started=time.monotonic();input_sha=hashlib.sha256(request.arguments_json.encode()).hexdigest()
        operation_steps=[0]
        def outcome(status,code='',effect='not_started',**values):
            value=ToolOutcome(request.id,request.name,status,code,effect,input_sha,
                              elapsed_seconds=time.monotonic()-started,operation_steps=operation_steps[0],**values)
            self.last_receipt=value.receipt()
            self.uncertain_effects |= effect=='uncertain'
            if self.observer is not None:self.observer(dict(self.last_receipt))
            return value
        if request.name not in self.policy.allowed:return outcome('denied','unselected')
        if control.canceled:return outcome('canceled')
        if len(request.arguments_json.encode())>self.policy.max_input_bytes:return outcome('limited','input_budget')
        if self.calls>=self.policy.max_calls:return outcome('limited','call_budget')
        if self._started is None:self._started=started
        remaining=self.policy.max_seconds-(started-self._started)
        if remaining<=0:return outcome('limited','time_budget')
        definition=self.catalog.describe(request.name);self.calls+=1
        async def call():
            with execution_scope(max_steps=self.policy.max_composition_steps,
                                 max_depth=self.policy.max_composition_depth) as budget:
                try:
                    if definition.is_async:value=self.catalog.invoke(request.name,request.arguments)
                    else:
                        context=copy_context()
                        async with aclosing(from_sync(lambda:iter((context.run(self.catalog.invoke,request.name,request.arguments),)))) as source:
                            value=await anext(source)
                    if inspect.isawaitable(value):value=await value
                    return self.catalog.serialize_result(request.name,value)
                finally:
                    operation_steps[0]=budget.used_steps
        def composition_limited(error):
            visited=set()
            for _ in range(64):
                if error is None or id(error) in visited:return False
                if isinstance(error,ExecutionLimitError):return True
                visited.add(id(error));error=error.__cause__
            return False
        operation=asyncio.create_task(call());canceled=asyncio.create_task(control.wait())
        try:
            ready,_=await asyncio.wait((operation,canceled),timeout=remaining,return_when=asyncio.FIRST_COMPLETED)
            if canceled in ready or operation not in ready:
                operation.cancel();await asyncio.gather(operation,return_exceptions=True)
                return outcome('canceled' if canceled in ready else 'limited','' if canceled in ready else 'time_budget','uncertain')
            try:value=operation.result()
            except CapabilityArgumentError:return outcome('denied','arguments')
            except CapabilityResultError:return outcome('failed','result','uncertain')
            except Exception as error:
                if composition_limited(error):return outcome('limited','composition_budget','uncertain')
                return outcome('failed','call_error','uncertain')
            try:raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
            except (ValueError,TypeError,UnicodeError):return outcome('failed','result','uncertain')
            if self.output_bytes+len(raw)>self.policy.max_output_bytes:return outcome('limited','output_budget','completed',output_bytes=len(raw))
            self.output_bytes+=len(raw)
            return outcome('completed',effect='completed',output_sha256=hashlib.sha256(raw).hexdigest(),output_bytes=len(raw),value=value)
        except asyncio.CancelledError:
            operation.cancel();await asyncio.gather(operation,return_exceptions=True)
            outcome('canceled','task_cancellation','uncertain');raise
        finally:
            canceled.cancel();await asyncio.gather(canceled,return_exceptions=True)
