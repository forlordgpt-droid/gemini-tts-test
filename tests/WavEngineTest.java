package com.dialogue.studio;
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
        List<int[]> ranges=WavEngine.consecutiveRanges(new boolean[]{true,true,true,true,false,true,true,true,true,true});
        if(ranges.size()!=2||!Arrays.equals(ranges.get(0),new int[]{0,3})||!Arrays.equals(ranges.get(1),new int[]{5,9}))throw new AssertionError("Nonconsecutive takes were not split");
        if(!WavEngine.consecutiveRanges(new boolean[]{false,false}).isEmpty())throw new AssertionError("Unready passages included");
        ranges=WavEngine.consecutiveRanges(new boolean[]{false,true,false,true,true,false});
        if(ranges.size()!=2||!Arrays.equals(ranges.get(0),new int[]{1,1})||!Arrays.equals(ranges.get(1),new int[]{3,4}))throw new AssertionError("Single and trailing ranges");
        ranges=WavEngine.consecutiveRanges(new boolean[]{true,true,true});
        if(ranges.size()!=1||!Arrays.equals(ranges.get(0),new int[]{0,2}))throw new AssertionError("Complete story");
        if(!WavEngine.consecutiveRanges(new boolean[0]).isEmpty())throw new AssertionError("Empty story");
        ByteArrayOutputStream withGap=new ByteArrayOutputStream();WavEngine.assemble(parts,withGap,r/2);
        if(withGap.size()!=44+2*WavEngine.total(parts,r/2))throw new AssertionError("Configurable gap failed");
        ScriptParser.Result parsed=ScriptParser.parse("TITLE: Test\nSCENE 1 - School\nACTION: Tobi runs.\n\nTOBI (nervous): Hello.\nDABIRA: Hi.\n\nSCENE 2 - Home\nANITA\n(softly)\nPlease sit.\n\nTOBI: Thank you.");
        if(parsed.lines.size()!=4||!parsed.title.equals("Test")||!parsed.lines.get(0).speaker.equals("TOBI")||!parsed.lines.get(0).direction.equals("nervous")||parsed.lines.get(2).scene!=1||!parsed.lines.get(2).text.equals("Please sit.")||!parsed.lines.get(2).direction.equals("softly")||!parsed.lines.get(0).context.contains("Tobi runs"))throw new AssertionError("Screenplay parse failed");
        parsed=ScriptParser.parse("**SCENE 1 - Street**\n**MAN:** [angry] Stop!\n\n**WOMAN:** Wait.");
        if(parsed.lines.size()!=2||!parsed.lines.get(0).direction.equals("angry")||!parsed.lines.get(0).text.equals("Stop!"))throw new AssertionError("Markdown parser failed");
        file.delete();System.out.println("WAV trimming, gain, assembly, timestamps and consecutive-ready range tests passed");
    }
}
