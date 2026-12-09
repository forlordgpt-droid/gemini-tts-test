package com.dialogue.studio;
import java.util.*;
import java.util.regex.*;

final class ScriptParser {
    static final Pattern SCENE=Pattern.compile("(?i)^(?:SCENE\\s+\\d+\\b.*|(?:INT\\.?\\s*/\\s*EXT\\.?|EXT\\.?\\s*/\\s*INT\\.?|INT\\.|EXT\\.|I/E\\.)\\s*.*)$");
    static final Pattern COLON=Pattern.compile("^([\\p{L}][\\p{L}\\p{N} ._’'\\-]{0,44}?)\\s*(?:\\(([^)]+)\\))?\\s*:\\s*(.*)$");
    static final Pattern CUE=Pattern.compile("^([\\p{Lu}][\\p{Lu}\\p{N} ._’'\\-]{0,44}?)(?:\\s*\\(([^)]+)\\))?$");
    static final Pattern DIRECTION=Pattern.compile("^[\\[(]([^\\]\\)]+)[\\])]\\s*(.*)$");
    static final Set<String> RESERVED=new HashSet<>(Arrays.asList("TITLE","ACTION","CAMERA","SHOT","SFX","MUSIC","SOUND","DESCRIPTION","SETTING","LOCATION","NOTE","NOTES","CUT TO","FADE IN","FADE OUT","TRANSITION","SCENE","CAST","NARRATION NOTE","END","TIME","VISUAL","DURATION","LIGHTING","DIALOGUE","ACTING","EMOTION"));
    static class Line {
        final int scene;
        final String sceneLabel, speaker, text, direction, context;
        Line(int scene,String sceneLabel,String speaker,String text,String direction,String context){this.scene=scene;this.sceneLabel=sceneLabel;this.speaker=speaker;this.text=text;this.direction=direction;this.context=context;}
    }
    static class Result {
        final List<Line> lines=new ArrayList<>();
        int ignored=0;
        String title="";
    }
    static String tidy(String s){return s.replace("\uFEFF","").replace("**","").replace("__","").replaceFirst("^#{1,6}\\s+","").trim();}
    static String role(String s){return s.trim().replaceAll("\\s+"," ").toUpperCase(Locale.ROOT);}
    static boolean reserved(String s){return RESERVED.contains(role(s))||role(s).matches("SCENE\\s+\\d+.*");}
    static String join(String a,String b){return a.isEmpty()?b:b.isEmpty()?a:a+" • "+b;}
    static void emit(Result out,int scene,String label,String speaker,String direction,String context,List<String> speech){
        String spoken=String.join(" ",speech).trim();
        if(!speaker.isEmpty()&&!spoken.isEmpty())out.lines.add(new Line(scene,label,role(speaker),spoken,direction,context));
    }
    static Result parse(String input){
        Result out=new Result();String[] rows=input.replace("\r\n","\n").replace('\r','\n').split("\n",-1);
        int scene=0;String label="Scene 1",speaker="",direction="",context="",lineContext="";
        List<String> speech=new ArrayList<>();
        boolean explicitScene=false;
        for(int n=0;n<rows.length;n++){
            String s=tidy(rows[n]);
            if(s.isEmpty()){
                if(!speech.isEmpty()){emit(out,scene,label,speaker,direction,lineContext,speech);speaker="";direction="";speech.clear();}
                continue;
            }
            if(s.startsWith("//")||s.startsWith("<!--")){out.ignored++;continue;}
            if(SCENE.matcher(s).matches()){
                emit(out,scene,label,speaker,direction,lineContext,speech);speech.clear();speaker="";direction="";context="";
                if(explicitScene||!out.lines.isEmpty())scene++;
                explicitScene=true;label=s;continue;
            }
            Matcher colon=COLON.matcher(s);
            boolean matched=colon.matches();
            if(matched&&reserved(colon.group(1))){
                emit(out,scene,label,speaker,direction,lineContext,speech);speech.clear();speaker="";direction="";
                if(role(colon.group(1)).equals("TITLE"))out.title=colon.group(3).trim();
                else {context=join(context,s);if(context.length()>500)context=context.substring(context.length()-500);out.ignored++;}
                continue;
            }
            if(matched&&!reserved(colon.group(1))){
                emit(out,scene,label,speaker,direction,lineContext,speech);speech.clear();
                speaker=colon.group(1);direction=colon.group(2)==null?"":colon.group(2).trim();lineContext=context;
                String words=colon.group(3).trim();
                Matcher d=DIRECTION.matcher(words);
                if(d.matches()){direction=join(direction,d.group(1).trim());words=d.group(2).trim();}
                if(!words.isEmpty())speech.add(words);
                continue;
            }
            Matcher cue=CUE.matcher(s);
            // Standalone uppercase speaker names (Fountain-style), not common production labels.
            if(cue.matches()&&!reserved(cue.group(1))&&!s.endsWith(".")&&n+1<rows.length&&!tidy(rows[n+1]).isEmpty()&&(!speaker.isEmpty()?speech.size()>0:true)){
                emit(out,scene,label,speaker,direction,lineContext,speech);speech.clear();speaker=cue.group(1);direction=cue.group(2)==null?"":cue.group(2).trim();lineContext=context;continue;
            }
            if(!speaker.isEmpty()){
                Matcher d=DIRECTION.matcher(s);
                if(d.matches()){direction=join(direction,d.group(1).trim());if(!d.group(2).trim().isEmpty())speech.add(d.group(2).trim());}
                else speech.add(s);
            }else{
                out.ignored++;context=join(context,s);if(context.length()>500)context=context.substring(context.length()-500);
            }
        }
        emit(out,scene,label,speaker,direction,lineContext,speech);
        return out;
    }
}
