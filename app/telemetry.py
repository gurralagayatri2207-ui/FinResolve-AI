"""Explicit Langfuse observation boundaries; never send complaint text or identifiers."""
import os
from contextlib import contextmanager

def enabled():
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))

@contextmanager
def observation(name,metadata=None):
    if not enabled():
        yield None
        return
    manager=None
    try:
        from langfuse import get_client
        manager=get_client().start_as_current_observation(as_type="span",name=name,metadata=metadata or {})
        span=manager.__enter__()
    except Exception:
        yield None
        return
    try:
        yield span
    finally:
        try: manager.__exit__(None,None,None)
        except Exception: pass

def report(span,output):
    if span is not None:
        try: span.update(output=output)
        except Exception: pass
