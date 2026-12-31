# 続けて話した1本を、真ん中の一番長い間で2つに分ける。 split.py 入力 出力0 出力1
import sys,numpy as np,soundfile as sf
x,sr=sf.read(sys.argv[1]);n=sr//100;e=np.array([np.abs(x[i:i+n]).max() for i in range(0,len(x),n)]);q=e<e.max()*.03
on=np.where(~q)[0];a,b=on[0],on[-1];best=(0,0);i=a
while i<b:
    if q[i]:
        j=i
        while q[j]:j+=1
        best=max(best,(j-i,i));i=j
    else:i+=1
c=(best[1]+best[0]//2)*n;print("間",best[0]*10,"ミリ秒、位置",round(c/sr,2),"/",round(len(x)/sr,2))
sf.write(sys.argv[2],x[:c],sr,subtype="PCM_16");sf.write(sys.argv[3],x[c:],sr,subtype="PCM_16")
