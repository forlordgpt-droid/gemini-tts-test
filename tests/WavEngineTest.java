package com.storytelling.studio;
import java.io.*;
import java.util.*;
public class WavEngineTest {
    public static void main(String[] args)throws Exception{
        File file=File.createTempFile("voice",".wav");int r=WavEngine.RATE;
        try(OutputStream out=new BufferedOutputStream(new FileOutputStream(file))){
            WavEngine.header(out,2L*r);
            for(int i=0;i<2*r;i++){int v=i<r/2||i>=r*3/2?0:(int)(1200*Math.sin(2*Math.PI*440*i/r));WavEngine.little(out,v,2);}
        }
        WavEngine.Part clean=WavEngine.analyze(file,true,true),natural=WavEngine.analyze(file,false,false);
        if(clean.length()>=2L*r||clean.length()<r||natural.length()!=2L*r||clean.gain<=1)throw new AssertionError("Analyze failed");
        ByteArrayOutputStream out=new ByteArrayOutputStream();List<WavEngine.Part> parts=Arrays.asList(clean,natural);
        WavEngine.assemble(parts,out);if(out.size()!=44+2*WavEngine.total(parts))throw new AssertionError("WAV length");
        if(!new String(out.toByteArray(),0,4).equals("RIFF"))throw new AssertionError("Header");
        if(!WavEngine.timestamp(r).equals("00:00:01,000"))throw new AssertionError("Timing");
        file.delete();System.out.println("WAV trimming, gain, assembly and timestamps passed");
    }
}
