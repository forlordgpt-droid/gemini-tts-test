package com.dialogue.studio;

import java.io.*;
import java.util.*;

final class WavEngine {
    static final int RATE=44100, BLOCK=882, GAP=RATE*180/1000;
    static void little(OutputStream o,long v,int n)throws IOException{for(int i=0;i<n;i++)o.write((int)(v>>(8*i))&255);}
    static void header(OutputStream o,long samples)throws IOException{
        long bytes=samples*2;
        if(bytes>0xffffffffL-36)throw new IOException("Recording is too large");
        o.write(new byte[]{'R','I','F','F'});little(o,36+bytes,4);o.write(new byte[]{'W','A','V','E','f','m','t',' '});
        little(o,16,4);little(o,1,2);little(o,1,2);little(o,RATE,4);little(o,RATE*2,4);little(o,2,2);little(o,16,2);
        o.write(new byte[]{'d','a','t','a'});little(o,bytes,4);
    }
    static void finish(File file)throws IOException{
        try(RandomAccessFile f=new RandomAccessFile(file,"rw")){
            if(f.length()<44)throw new IOException("Empty recording");
            long bytes=f.length()-44;f.seek(4);writeLE(f,36+bytes);f.seek(40);writeLE(f,bytes);
        }
    }
    static void writeLE(RandomAccessFile f,long n)throws IOException{for(int i=0;i<4;i++)f.write((int)(n>>(i*8))&255);}
    static long samples(File f){return Math.max(0,(f.length()-44)/2);}
    static int readSample(InputStream in)throws IOException{
        int low=in.read(),high=in.read();if(low<0||high<0)throw new EOFException("Truncated WAV file");
        return (short)(low|(high<<8));
    }
    static InputStream at(File file,long offset)throws IOException{
        FileInputStream in=new FileInputStream(file);
        try{in.getChannel().position(offset);return new BufferedInputStream(in,65536);}catch(IOException ex){in.close();throw ex;}
    }
    static List<int[]> consecutiveRanges(boolean[] ready){
        ArrayList<int[]> ranges=new ArrayList<>();
        for(int i=0;i<ready.length;){
            if(!ready[i]){i++;continue;}
            int start=i++;while(i<ready.length&&ready[i])i++;
            ranges.add(new int[]{start,i-1});
        }
        return ranges;
    }
    static class Part {
        final File file; final long start,end;final double gain;
        Part(File f,long s,long e,double g){file=f;start=s;end=e;gain=g;}
        long length(){return end-start;}
    }
    static Part analyze(File file,boolean trim,boolean normalize)throws IOException{
        long count=samples(file), first=-1,last=-1, pos=0;double sum=0;long voiced=0;int peak=0;
        if(count==0)throw new IOException("An accepted take is empty");
        try(InputStream f=at(file,44)){
            while(pos<count){
                int n=(int)Math.min(BLOCK,count-pos);double sq=0;int pk=0;
                for(int i=0;i<n;i++){int v=readSample(f);sq+=(double)v*v;pk=Math.max(pk,Math.abs(v));}
                if(Math.sqrt(sq/n)>220){if(first<0)first=pos;last=pos+n;sum+=sq;voiced+=n;}
                peak=Math.max(peak,pk);pos+=n;
            }
        }
        long start=0,end=count;
        if(trim&&first>=0){start=Math.max(0,first-RATE*160/1000);end=Math.min(count,last+RATE*220/1000);}
        double gain=1;
        if(normalize&&voiced>0&&peak>0){
            gain=Math.min(2.0,Math.max(0.35,3300/Math.sqrt(sum/voiced)));
            gain=Math.min(gain,30000.0/peak);
        }
        return new Part(file,start,end,gain);
    }
    static long total(List<Part> parts){return total(parts,GAP);}
    static long total(List<Part> parts,int gap){long n=0;for(Part p:parts)n+=p.length();return n+(long)gap*Math.max(0,parts.size()-1);}
    static void assemble(List<Part> parts,OutputStream output)throws IOException{assemble(parts,output,GAP);}
    static void assemble(List<Part> parts,OutputStream output,int gap)throws IOException{
        if(gap<0||gap>RATE*10)throw new IOException("Invalid dialogue gap");
        if(parts.isEmpty())throw new IOException("No takes selected");
        BufferedOutputStream o=new BufferedOutputStream(output,65536);header(o,total(parts,gap));
        byte[] silence=new byte[gap*2];int fade=RATE*8/1000;
        for(int idx=0;idx<parts.size();idx++){
            Part p=parts.get(idx);
            try(InputStream f=at(p.file,44+p.start*2)){
                long len=p.length();
                for(long i=0;i<len;i++){
                    int raw=readSample(f);double edge=Math.min(1.0,Math.min((i+1.0)/fade,(len-i)/(double)fade));
                    int value=(int)Math.round(raw*p.gain*edge);
                    value=Math.max(-32768,Math.min(32767,value));o.write(value&255);o.write((value>>8)&255);
                }
            }
            if(idx+1<parts.size())o.write(silence);
        }
        o.flush();
    }
    static String seconds(long samples){return String.format(Locale.US,"%.3f",samples/(double)RATE);}
    static String timestamp(long samples){
        long ms=Math.round(samples*1000.0/RATE);
        return String.format(Locale.US,"%02d:%02d:%02d,%03d",ms/3600000,(ms/60000)%60,(ms/1000)%60,ms%1000);
    }
}
