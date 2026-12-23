from experiments.formal import execute, ROOT, GENERATE
from direct7 import Client,p
from pathlib import Path
from hashlib import sha256
folder=ROOT/'results/runs/formal-direct-7'
backend={'model':Client.model,'weights':next((Path.home()/'.ollama/models/blobs').glob('sha256-4c27e0*')).name,
         'prompt':'newlines replaced by spaces','sampler':'greedy',
         'adapter':[sha256(Path('.local',f).read_bytes()).hexdigest() for f in ('probe','direct7.py')]}
try:
    execute(folder,'test',GENERATE,Client(),backend=backend)
finally:
    p.stdin.close()
    p.wait()
from experiments.report import report
report(folder)
