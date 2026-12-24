"""Keep native OpticStudio messages out of MCP's JSON-lines stream on Windows."""
import sys, os, ctypes, msvcrt
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
pipe=os.dup(1)
os.dup2(2,1)
ctypes.windll.kernel32.SetStdHandle(-11,ctypes.c_void_p(msvcrt.get_osfhandle(2)))
sys.stdout=os.fdopen(pipe,'w',encoding='utf8',buffering=1,newline='\n')
from zemax_mcp.server import main
main()
