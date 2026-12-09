import numpy as np
from scipy.io.wavfile import write
from scipy.signal import butter,sosfilt
sr=48000; dur=20; n=sr*dur; rng=np.random.default_rng(19)
L=np.zeros(n);R=np.zeros(n)
def tone(t0,d,f,amp,pan=.5,style='pluck'):
 i=int(t0*sr); m=min(int(d*sr),n-i)
 if m<=0:return
 t=np.arange(m)/sr; a=np.minimum(1,t/.014)*np.minimum(1,(d-t)/.05)
 if style=='pluck': y=(np.sin(2*np.pi*f*t)+.23*np.sin(4*np.pi*f*t)+.08*np.sin(6*np.pi*f*t))*np.exp(-t*4)*a
 elif style=='pad': y=(np.sin(2*np.pi*f*t)+.22*np.sin(2*np.pi*(f*1.003)*t)+.11*np.sin(4*np.pi*f*t))*np.minimum(1,t/.22)*np.minimum(1,(d-t)/.4)
 else:y=np.sin(2*np.pi*(f*t-40*t*t))*np.exp(-t*20)*a
 L[i:i+m]+=amp*y*np.sqrt(1-pan);R[i:i+m]+=amp*y*np.sqrt(pan)
beat=60/112
chords=[[48,55,60,64],[45,52,57,60],[41,48,53,57],[43,50,55,59]]
hz=lambda midi:440*2**((midi-69)/12)
for b in range(38):
 t=b*beat; chord=chords[(b//4)%4]
 if b%4==0:
  for j,m in enumerate(chord):tone(t,2.1,hz(m),.035,.24+j*.17,'pad')
 tone(t,.4,hz(chord[0]-12),.10,.5)
 if b%2==0:tone(t,.16,69,.12,.5,'kick')
 for j in range(2):
  m=chord[(b+j)%4]+(12 if j==0 else 24)
  tone(t+j*beat/2,.32,hz(m),.064,.25+.5*j)
 if b%2==1:
  i=int(t*sr);m=min(int(.095*sr),n-i);q=rng.normal(size=m)*np.exp(-np.arange(m)/sr*46);q=sosfilt(butter(2,3200,'highpass',fs=sr,output='sos'),q);L[i:i+m]+=.025*q;R[i:i+m]+=.025*q
for j in range(23):tone(.62+j*1.85/23,.065,1350+(j%3)*140,.035,.45)
for t,f in [(2.67,850),(3.1,1047),(4.42,660),(5.85,990),(6.6,523),(8.15,784),(15.7,1047),(16.3,880),(16.9,1175),(18.3,1319)]:tone(t,.25,f,.055,.53)
for t0,d in [(6.25,1.8),(9.1,1.2),(13.7,1.0)]:
 i=int(t0*sr);m=int(d*sr);tt=np.arange(m)/sr;q=sosfilt(butter(2,[260,2800],'bandpass',fs=sr,output='sos'),rng.normal(size=m))*np.sin(np.pi*tt/d)**2*.039;L[i:i+m]+=q;R[i:i+m]+=np.roll(q,97)
fade=np.minimum(1,np.arange(n)/(sr*.14))*np.minimum(1,(n-np.arange(n))/(sr*.55))
a=np.stack([L*fade,R*fade],axis=1);a=np.tanh(a*1.4);a=a/max(.7,np.max(np.abs(a)))*.87
write('music.wav',sr,(a*32767).astype(np.int16))