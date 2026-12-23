import subprocess,sys
r=subprocess.run([sys.executable,"-u","skripta/preuzmi.py"],capture_output=True,text=True)
open("proba.txt","w").write(r.stdout[-6000:]+r.stderr[-1500:])
open("proba_podaci.txt","w").write(open("podaci.txt").read())
