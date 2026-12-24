"""Local stdio only. Run only the two project scripts in a new standalone session."""
import asyncio, json, os, sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
root=Path(__file__).resolve().parents[1]
async def main():
    server=StdioServerParameters(command=sys.executable,args=['-X','utf8',str(root/'src'/'stdio_bridge.py')],
        cwd=str(Path(sys.argv[1]).resolve()),env={**os.environ,'PYTHONUTF8':'1'})
    async with stdio_client(server) as (rd,wr),ClientSession(rd,wr) as s:
        await s.initialize()
        async def call(tool,**args):
            out=await s.call_tool(tool,args)
            if out.isError: raise RuntimeError(out.content[0].text)
            return out.structuredContent or json.loads(out.content[0].text)
        tools=[t.name for t in (await s.list_tools()).tools]
        info=await call('zemax_connect',mode='standalone')
        log={'bridge':'webworn/zemax-mcp-server','tools':len(tools),'mode':info['mode'],'edition':info['edition']}
        try:
            for script in ('build','pop'):
                code=(root/'src'/f'{script}.py').read_text(encoding='utf8')
                out=await call('zemax_eval',code='from pathlib import Path\nroot=Path('+repr(str(root))+')\n'+code)
                log[script]=out['result']
            assert log['build'][0] and log['pop']==35
        finally:
            await call('zemax_disconnect')
        (root/'data'/'mcp_run.json').write_text(json.dumps(log,indent=2),encoding='utf8')
        print(log)
if __name__=='__main__': asyncio.run(main())

