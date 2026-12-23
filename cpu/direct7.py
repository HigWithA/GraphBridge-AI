import subprocess,glob,time,json
from src.pipeline import run,parse
from src.generation.prompts import prompt
from src.retrieval.dataset import DATA,read
lib='/Applications/Ollama.app/Contents/Resources/'
p=subprocess.Popen(['.local/probe',glob.glob('/Users/hig/.ollama/models/blobs/sha256-4c27e0*')[0],lib+'libggml-cpu-x64.so'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
class Client:
 model="gemma4:e4b-direct"
 def stream(self,s):
    print(s.replace('\n',' '),file=p.stdin,flush=True)
    line=p.stdout.readline()
    if not line: raise RuntimeError(p.poll())
    yield {"token":line.strip()}
    yield {"usage":{}}
