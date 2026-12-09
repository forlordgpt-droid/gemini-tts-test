package com.dialogue.studio;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.*;
import android.net.Uri;
import android.os.*;
import android.provider.OpenableColumns;
import android.view.*;
import android.widget.*;
import org.json.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;

public class MainActivity extends Activity {
    private static final int BG=0xff10141b, PANEL=0xff1c2430, FG=0xfff2f5fa, MUTED=0xffa9b6c9, ACCENT=0xff78ddc6, RED=0xffe85d68;
    private static final int IMPORT=101, EXPORT_WAV=102, EXPORT_ZIP=103, MIC=104, EXPORT_READY=105, EXPORT_ACTOR=106;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private File folder,project;private JSONObject data;private JSONArray segments;private int index=0;
    private LinearLayout root,body;private TextView status,meter,clock,progress,scriptView,paceLabel;private ProgressBar level;
    private Button recordButton,acceptButton,playButton,discardButton,prevButton,nextButton,exportButton;
    private EditText titleInput,scriptInput;private MediaPlayer player;
    private ArrayList<Integer> exportSelection=new ArrayList<>();private String exportLabel="",actorScript="",actorFile="";private File previewFile;private AlertDialog previewDialog;private boolean foreground=false;
    private AudioRecord audio;private Thread writer;private volatile boolean recording=false;private volatile int amplitude=0;private volatile IOException recordingError;
    private File activeFile;private long recordStart;private boolean busy=false,recordScreen=false;private int targetWpm=160,textSize=25,gapMs=180;
    private String scopeType="all",scopeKey="";private ArrayList<Integer> order=new ArrayList<>();private boolean autoCue=false,dashboardScreen=false;
    private final Runnable ticker=new Runnable(){public void run(){
        if(recording&&recordScreen){long sec=(SystemClock.elapsedRealtime()-recordStart)/1000;clock.setText(String.format(Locale.US,"%02d:%02d",sec/60,sec%60));level.setProgress(amplitude);int w=words(currentText());paceLabel.setText("Target: "+targetWpm+" wpm  •  "+Math.max(1,Math.round(w*60f/targetWpm))+" s for this passage");ui.postDelayed(this,150);}
    }};
    @Override public void onCreate(Bundle b){
        super.onCreate(b);getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);folder=new File(getFilesDir(),"dialogue-projects");folder.mkdirs();
        if(b!=null&&b.getString("projectId")!=null){
            open(new File(folder,b.getString("projectId")));
            exportSelection=b.getIntegerArrayList("exportSelection");if(exportSelection==null)exportSelection=new ArrayList<>();exportLabel=b.getString("exportLabel","");actorScript=b.getString("actorScript","");
            if(b.getBoolean("recordScreen")&&project!=null&&data!=null)enterScope(scopeType,scopeKey,true);
        }else if(b!=null&&b.getBoolean("draft")){showNew();titleInput.setText(b.getString("draftTitle",""));scriptInput.setText(b.getString("draftScript",""));}
        else showLibrary();
    }
    @Override protected void onSaveInstanceState(Bundle out){
        super.onSaveInstanceState(out);
        if(project!=null&&data!=null){out.putString("projectId",project.getName());out.putBoolean("recordScreen",recordScreen);out.putIntegerArrayList("exportSelection",exportSelection);out.putString("exportLabel",exportLabel);if(actorScript.length()<200000)out.putString("actorScript",actorScript);}
        else if(titleInput!=null&&scriptInput!=null){out.putBoolean("draft",true);out.putString("draftTitle",titleInput.getText().toString());String s=scriptInput.getText().toString();if(s.length()<150000)out.putString("draftScript",s);}
    }
    private int dp(float n){return (int)(getResources().getDisplayMetrics().density*n+.5f);}
    private GradientDrawable bg(int color,int radius){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));return d;}
    private TextView txt(String s,int size,int color){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);t.setFontFeatureSettings("kern");t.setLineSpacing(dp(3),1);return t;}
    private TextView heading(String s,int size){TextView t=txt(s,size,FG);t.setTypeface(Typeface.DEFAULT,Typeface.BOLD);return t;}
    private LinearLayout column(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
    private LinearLayout row(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.HORIZONTAL);l.setGravity(Gravity.CENTER_VERTICAL);return l;}
    private void add(LinearLayout l,View v,int top){LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=dp(top);l.addView(v,p);}
    private void weighted(LinearLayout l,View v){LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,-2,1);p.setMargins(dp(2),0,dp(2),0);l.addView(v,p);}
    private Button button(String label,int color,int text,Runnable action){Button b=new Button(this);b.setText(label);b.setAllCaps(false);b.setTextSize(15);b.setTextColor(text);b.setBackground(bg(color,14));b.setMinHeight(dp(50));b.setPadding(dp(10),dp(10),dp(10),dp(10));b.setOnClickListener(v->action.run());return b;}
    private Button secondary(String label,Runnable action){return button(label,PANEL,FG,action);}
    private void init(String name,String caption){
        root=column();root.setBackgroundColor(BG);root.setPadding(dp(18),dp(16),dp(18),dp(16));
        root.setOnApplyWindowInsetsListener((v,in)->{v.setPadding(dp(18)+in.getSystemWindowInsetLeft(),dp(16)+in.getSystemWindowInsetTop(),dp(18)+in.getSystemWindowInsetRight(),dp(16)+in.getSystemWindowInsetBottom());return in.consumeSystemWindowInsets();});
        getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);
        add(root,txt("DIALOGUE  /  STUDIO",12,ACCENT),0);add(root,heading(name,27),5);add(root,txt(caption,14,MUTED),4);
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(false);body=column();scroll.addView(body);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,0,1);p.topMargin=dp(12);root.addView(scroll,p);setContentView(root);
    }
    private void showLibrary(){
        if(busy||recording){toast("Finish processing first");return;}
        releasePlayer();recordScreen=false;dashboardScreen=false;project=null;data=null;segments=null;init("Your films","Private, offline dialogue recording");
        add(body,button("+ Import screenplay",ACCENT,BG,this::showNew),8);File[] files=folder.listFiles(File::isDirectory);
        if(files==null||files.length==0){add(body,txt("Import your screenplay and record each character’s dialogue. No internet needed.",17,MUTED),22);return;}
        Arrays.sort(files,(a,b)->Long.compare(b.lastModified(),a.lastModified()));
        for(File f:files){try{JSONObject j=read(f);JSONArray a=j.getJSONArray("segments");int done=0;for(int k=0;k<a.length();k++)if(!a.getJSONObject(k).optString("accepted","").isEmpty())done++;
            LinearLayout card=column();card.setBackground(bg(PANEL,16));card.setPadding(dp(16),dp(12),dp(16),dp(12));add(card,heading(j.optString("title","Untitled"),20),0);add(card,txt(done+" / "+a.length()+" dialogue lines accepted",14,MUTED),6);
            LinearLayout r=row();weighted(r,button("Open",ACCENT,BG,()->open(f)));weighted(r,secondary("Delete",()->new AlertDialog.Builder(this).setTitle("Delete film project?").setMessage("This permanently removes local audio and script. Export a backup first.").setNegativeButton("Cancel",null).setPositiveButton("Delete",(d,w)->{delete(f);showLibrary();}).show()));add(card,r,12);add(body,card,12);
        }catch(Exception ex){add(body,txt("A project could not be opened: "+f.getName(),14,RED),10);}}
    }
    private static void delete(File f){File[] kids=f.listFiles();if(kids!=null)for(File k:kids)delete(k);f.delete();}
    private static final String SAMPLE="TITLE: The Missing Envelope\n\nSCENE 1 - SCHOOL CORRIDOR\nACTION: Tobi rushes toward Dabira, holding an empty envelope.\n\nTOBI (worried): Dabira, did you see the envelope I left on the desk?\n\nDABIRA (surprised): The one with the money for your school trip?\n\nTOBI: Yes. I only turned around for a minute.\n\nDABIRA (reassuring): Calm down. Let's ask Anita before we panic.\n\nSCENE 2 - CLASSROOM\nACTION: Anita looks up from her books.\n\nANITA (confused): Why are you both looking at me like that?\n\nTOBI (quietly): My envelope is missing.\n\nANITA: You mean this one? It fell under my chair. I kept it safe.\n\nDABIRA (laughing): See? You nearly turned this classroom upside down!\n\nTOBI (relieved): Anita, thank you. You just saved my entire week.\n";
    private void showNew(){
        recordScreen=false;dashboardScreen=false;
        init("New film","Import a UTF-8 text screenplay or paste it below.");
        titleInput=new EditText(this);titleInput.setSingleLine(true);titleInput.setHint("Film title (optional)");titleInput.setTextColor(FG);titleInput.setHintTextColor(MUTED);titleInput.setBackground(bg(PANEL,12));titleInput.setPadding(dp(14),dp(12),dp(14),dp(12));add(body,titleInput,8);
        LinearLayout r=row();
        weighted(r,secondary("Import script",()->{Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.setType("*/*");i.addCategory(Intent.CATEGORY_OPENABLE);startActivityForResult(i,IMPORT);}));
        weighted(r,secondary("Use sample",()->{titleInput.setText("The Missing Envelope");scriptInput.setText(SAMPLE);}));
        add(body,r,10);
        add(body,txt("Recommended format: SCENE 1 - Location, then CHARACTER (emotion): Spoken dialogue. Leave a blank line after each speech. Prefix action descriptions with ACTION:. Standalone uppercase speaker cues also supported.",14,MUTED),12);
        scriptInput=new EditText(this);scriptInput.setGravity(Gravity.TOP);scriptInput.setTextColor(FG);scriptInput.setHintTextColor(MUTED);scriptInput.setTextSize(16);scriptInput.setHint("SCENE 1 - Classroom\nTOBI (nervous): Can I talk to you?\nDABIRA: Of course.");scriptInput.setMinLines(9);scriptInput.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE|android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);scriptInput.setBackground(bg(PANEL,12));scriptInput.setPadding(dp(14),dp(12),dp(14),dp(12));add(body,scriptInput,12);
        add(body,button("Review detected dialogue",ACCENT,BG,this::createProject),14);add(body,secondary("Back to projects",this::showLibrary),8);
    }
    static int words(String s){return s.trim().isEmpty()?0:s.trim().split("\\s+").length;}
    private void createProject(){
        String title=titleInput.getText().toString().trim(),script=scriptInput.getText().toString().trim();
        if(script.isEmpty()){toast("Paste or import a screenplay first");return;}if(script.length()>1000000){toast("Use a script smaller than 1 MB");return;}
        ScriptParser.Result result=ScriptParser.parse(script);
        if(result.lines.isEmpty()){toast("No dialogue found. Use CHARACTER: dialogue or try the sample.");return;}
        if(result.lines.size()>10000){toast("Use fewer than 10,000 lines per project.");return;}
        final String name=title.isEmpty()?(result.title.isEmpty()?"Untitled film":result.title):title;
        LinkedHashSet<String> roles=new LinkedHashSet<>();LinkedHashSet<Integer> scenes=new LinkedHashSet<>();
        StringBuilder preview=new StringBuilder();
        for(ScriptParser.Line line:result.lines){roles.add(line.speaker);scenes.add(line.scene);if(preview.length()<1100)preview.append(line.speaker).append(": ").append(line.text).append("\n\n");}
        new AlertDialog.Builder(this).setTitle("Review screenplay")
            .setMessage(result.lines.size()+" dialogue lines • "+roles.size()+" characters • "+scenes.size()+" scenes\n\nCharacters: "+String.join(", ",roles)+"\n\n"+result.ignored+" non-dialogue lines treated as notes/context.\n\nPreview:\n"+preview+"\nVerify that speaker names and dialogue are correct.")
            .setPositiveButton("Create project",(d,w)->finishCreate(name,script,result))
            .setNegativeButton("Edit script",null).show();
    }
    private void finishCreate(String title,String script,ScriptParser.Result parsed){
        try{
            project=new File(folder,UUID.randomUUID().toString());if(!project.mkdirs())throw new IOException("Unable to create project");
            targetWpm=160;textSize=25;gapMs=180;autoCue=false;scopeType="all";scopeKey="";
            data=new JSONObject();data.put("title",title);data.put("script",script);data.put("position",0);
            segments=new JSONArray();for(ScriptParser.Line p:parsed.lines){
                JSONObject j=new JSONObject();j.put("text",p.text);j.put("speaker",p.speaker);j.put("scene",p.scene);j.put("sceneLabel",p.sceneLabel);j.put("direction",p.direction);j.put("context",p.context);j.put("accepted","");j.put("pending","");segments.put(j);
            }
            data.put("segments",segments);index=0;save();showDashboard();
        }catch(Exception ex){toast("Could not create project: "+ex.getMessage());}
    }
    private static JSONObject read(File f)throws Exception{try(InputStream in=new FileInputStream(new File(f,"project.json"))){return new JSONObject(new String(readBytes(in,3000000),StandardCharsets.UTF_8));}}
    private static byte[] readBytes(InputStream in,int max)throws IOException{ByteArrayOutputStream b=new ByteArrayOutputStream();byte[] a=new byte[8192];int n;while((n=in.read(a))!=-1){if(b.size()+n>max)throw new IOException("File is too large");b.write(a,0,n);}return b.toByteArray();}
    private void save()throws Exception{
        data.put("position",index);data.put("targetWpm",targetWpm);data.put("textSize",textSize);data.put("gapMs",gapMs);data.put("autoCue",autoCue);data.put("scopeType",scopeType);data.put("scopeKey",scopeKey);
        File temp=new File(project,"project.json.tmp");try(FileOutputStream o=new FileOutputStream(temp)){o.write(data.toString().getBytes(StandardCharsets.UTF_8));o.getFD().sync();}
        if(!temp.renameTo(new File(project,"project.json")))throw new IOException("Could not save project");
    }
    private boolean safeSave(){try{save();return true;}catch(Exception ex){toast("Save failed: "+ex.getMessage());return false;}}
    private void open(File f){try{project=f;data=read(f);segments=data.getJSONArray("segments");index=Math.max(0,Math.min(segments.length()-1,data.optInt("position",0)));targetWpm=data.optInt("targetWpm",160);textSize=data.optInt("textSize",25);gapMs=data.optInt("gapMs",180);autoCue=data.optBoolean("autoCue",false);scopeType=data.optString("scopeType","all");scopeKey=data.optString("scopeKey","");recover();showDashboard();}catch(Exception ex){toast("Could not open project: "+ex.getMessage());}}
    private void recover()throws Exception{
        File[] files=project.listFiles((dir,name)->name.endsWith(".recording"));if(files!=null)for(File f:files){
            if(WavEngine.samples(f)<WavEngine.RATE/5){f.delete();continue;}
            try{int id=Integer.parseInt(f.getName().split("_")[0]);WavEngine.finish(f);File dest=new File(project,f.getName().replace(".recording",".wav"));
                if(f.renameTo(dest)&&id>=0&&id<segments.length()&&segments.getJSONObject(id).optString("pending","").isEmpty())segments.getJSONObject(id).put("pending",dest.getName());
            }catch(Exception ignored){}
        }save();
    }
    private JSONObject current(){return segments.optJSONObject(index);}
    private String currentText(){return current().optString("text");}
    private String pending(){return current().optString("pending","");}
    private String accepted(){return current().optString("accepted","");}
    private int countDone(){int n=0;for(int i=0;i<segments.length();i++)if(isReady(i))n++;return n;}
    private String speaker(int i){return segments.optJSONObject(i).optString("speaker","UNKNOWN");}
    private String sceneLabel(int i){return segments.optJSONObject(i).optString("sceneLabel","Scene 1");}
    private int scene(int i){return segments.optJSONObject(i).optInt("scene",0);}
    private ArrayList<Integer> indices(String type,String key){
        ArrayList<Integer> out=new ArrayList<>();
        for(int i=0;i<segments.length();i++){
            if(type.equals("all")||(type.equals("character")&&speaker(i).equals(key))||(type.equals("scene")&&Integer.toString(scene(i)).equals(key)))out.add(i);
        }
        return out;
    }
    private LinkedHashMap<String,ArrayList<Integer>> groups(String type){
        LinkedHashMap<String,ArrayList<Integer>> map=new LinkedHashMap<>();
        for(int i=0;i<segments.length();i++){
            String key=type.equals("character")?speaker(i):Integer.toString(scene(i));
            if(!map.containsKey(key))map.put(key,new ArrayList<>());map.get(key).add(i);
        }
        return map;
    }
    private String scopeLabel(){return scopeType.equals("character")?scopeKey:scopeType.equals("scene")?sceneLabel(index):"Full screenplay";}
    private int doneIn(List<Integer> ids){int n=0;for(int i:ids)if(isReady(i))n++;return n;}
    private boolean isReady(int i){
        String name=segments.optJSONObject(i).optString("accepted","");
        File f=new File(project,name);return !name.isEmpty()&&f.isFile()&&WavEngine.samples(f)>0;
    }
    private int pos(){return Math.max(0,order.indexOf(index));}
    private void enterScope(String type,String key,boolean resume){
        if(recording||busy)return;
        scopeType=type;scopeKey=key;order=indices(type,key);if(order.isEmpty()){toast("No dialogue lines");return;}
        if(!resume||!order.contains(index)){
            index=order.get(0);for(int k:order){if(!isReady(k)){index=k;break;}}
        }
        safeSave();showRecorder();
    }
    private void step(int delta){int p=pos()+delta;if(p>=0&&p<order.size())move(order.get(p));}
    private void showDashboard(){
        if(busy||recording){toast("Finish processing first");return;}
        if(project==null||data==null){showLibrary();return;}
        releasePlayer();recordScreen=false;dashboardScreen=true;
        init(data.optString("title","Film"),"Your recording dashboard");
        LinkedHashMap<String,ArrayList<Integer>> characters=groups("character"),scenes=groups("scene");
        add(body,heading(countDone()+" / "+segments.length()+" lines accepted",21),4);
        ProgressBar bar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);bar.setMax(segments.length());bar.setProgress(countDone());bar.setProgressTintList(ColorStateList.valueOf(ACCENT));add(body,bar,5);
        add(body,txt(characters.size()+" characters  •  "+scenes.size()+" scenes",14,MUTED),5);
        add(body,button("Continue last recording",ACCENT,BG,()->enterScope(scopeType,scopeKey,true)),12);
        add(body,secondary("Record in screenplay order",()->enterScope("all","",false)),6);
        add(body,heading("Record by character",20),16);
        for(Map.Entry<String,ArrayList<Integer>> e:characters.entrySet()){
            String key=e.getKey();ArrayList<Integer> ids=e.getValue();LinearLayout card=column();card.setPadding(dp(12),dp(8),dp(12),dp(8));card.setBackground(bg(PANEL,13));
            TextView label=heading(key,18);label.setTextColor(roleColor(key));add(card,label,0);add(card,txt(doneIn(ids)+" / "+ids.size()+" accepted",13,MUTED),3);
            LinearLayout actions=row();weighted(actions,button("Record",ACCENT,BG,()->enterScope("character",key,false)));weighted(actions,secondary("Actor script",()->exportActorScript(key)));add(card,actions,7);add(body,card,7);
        }
        add(body,heading("Record by scene",20),16);
        for(Map.Entry<String,ArrayList<Integer>> e:scenes.entrySet()){
            String key=e.getKey();ArrayList<Integer> ids=e.getValue();
            add(body,secondary(sceneLabel(ids.get(0))+"  •  "+doneIn(ids)+"/"+ids.size(),()->enterScope("scene",key,false)),6);
        }
        add(body,secondary("Listen / export ready dialogue",()->chooseReadyScope()),14);
        add(body,secondary("Export production package",this::exportMenu),6);
        add(body,secondary("Back to projects",()->{safeSave();showLibrary();}),6);
    }
    private int roleColor(String speaker){
        int[] colors={0xff78ddc6,0xff91c4ff,0xffd4a6ff,0xffffaccc,0xffffcf85,0xffb3e683};
        return colors[Math.floorMod(speaker.hashCode(),colors.length)];
    }
    private void playCue(){
        if(recording||busy||index<=0||scene(index-1)!=scene(index)){toast("No earlier dialogue in this scene.");return;}
        if(!isReady(index-1)){toast("Previous dialogue has not been accepted yet.");return;}
        playTakeFile(new File(project,segments.optJSONObject(index-1).optString("accepted")),"Cue: "+speaker(index-1));
    }
    private void exportActorScript(String role){
        if(recording||busy)return;
        StringBuilder b=new StringBuilder("FILM: ").append(data.optString("title")).append("\nCHARACTER: ").append(role).append("\n\nOnly speak the lines marked RECORD. Other dialogue is provided for context.\n\n");
        for(int i:indices("character",role)){
            JSONObject j=segments.optJSONObject(i);
            b.append(sceneLabel(i)).append(" / Line ").append(i+1).append("\n");
            if(!j.optString("context").isEmpty())b.append("Context: ").append(j.optString("context")).append("\n");
            if(i>0&&scene(i-1)==scene(i))b.append("Previous cue — ").append(speaker(i-1)).append(": ").append(segments.optJSONObject(i-1).optString("text")).append("\n");
            if(!j.optString("direction").isEmpty())b.append("Acting direction: ").append(j.optString("direction")).append("\n");
            b.append("RECORD — ").append(role).append(": ").append(j.optString("text")).append("\n");
            if(i+1<segments.length()&&scene(i+1)==scene(i))b.append("Next cue — ").append(speaker(i+1)).append(": ").append(segments.optJSONObject(i+1).optString("text")).append("\n");
            b.append("\n");
        }
        actorScript=b.toString();actorFile=safeName(role)+"_actor_script.txt";
        Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("text/plain");i.putExtra(Intent.EXTRA_TITLE,actorFile);startActivityForResult(i,EXPORT_ACTOR);
    }
    private void showRecorder(){
        recordScreen=true;dashboardScreen=false;order=indices(scopeType,scopeKey);
        // Recording controls are fixed to the screen; only the passage panel scrolls.
        root=column();root.setBackgroundColor(BG);root.setPadding(dp(12),dp(8),dp(12),dp(8));
        root.setOnApplyWindowInsetsListener((v,in)->{
            v.setPadding(dp(12)+in.getSystemWindowInsetLeft(),dp(8)+in.getSystemWindowInsetTop(),dp(12)+in.getSystemWindowInsetRight(),dp(8)+in.getSystemWindowInsetBottom());
            return in.consumeSystemWindowInsets();
        });
        getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);
        LinearLayout header=row();
        LinearLayout labels=column();
        TextView storyTitle=heading(scopeLabel(),20);storyTitle.setSingleLine(true);storyTitle.setEllipsize(android.text.TextUtils.TruncateAt.END);
        add(labels,storyTitle,0);
        progress=txt("",13,ACCENT);progress.setSingleLine(true);progress.setEllipsize(android.text.TextUtils.TruncateAt.END);add(labels,progress,3);
        header.addView(labels,new LinearLayout.LayoutParams(0,-2,1));
        Button more=secondary("More ⋮",this::recorderMenu);more.setMinWidth(dp(68));more.setMinHeight(dp(44));
        header.addView(more,new LinearLayout.LayoutParams(-2,-2));
        add(root,header,0);
        ProgressBar completion=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);completion.setMax(segments.length());completion.setProgress(countDone());completion.setProgressTintList(ColorStateList.valueOf(ACCENT));add(root,completion,3);
        LinearLayout nav=row();prevButton=secondary("‹ Previous",()->step(-1));nextButton=secondary("Next ›",()->step(1));
        weighted(nav,prevButton);weighted(nav,secondary("Jump",this::jump));weighted(nav,nextButton);add(root,nav,4);

        ScrollView passageScroll=new ScrollView(this);
        passageScroll.setFillViewport(true);
        passageScroll.setVerticalScrollBarEnabled(true);
        passageScroll.setBackground(bg(PANEL,16));
        LinearLayout panel=column();panel.setPadding(dp(16),dp(14),dp(16),dp(14));
        add(panel,txt(sceneLabel(index),12,MUTED),0);
        TextView who=heading("RECORDING  •  "+speaker(index),17);who.setTextColor(roleColor(speaker(index)));add(panel,who,6);
        if(!current().optString("context").isEmpty())add(panel,txt(ellipsize(current().optString("context"),220),12,MUTED),6);
        if(index>0&&scene(index-1)==scene(index)){
            TextView prev=txt(speaker(index-1)+"  •  PREVIOUS",12,roleColor(speaker(index-1)));add(panel,prev,10);
            add(panel,txt(segments.optJSONObject(index-1).optString("text"),15,MUTED),3);
            if(isReady(index-1))add(panel,secondary("▶ Play previous cue",this::playCue),5);
        }
        String direction=current().optString("direction");
        if(!direction.isEmpty())add(panel,txt("ACTING  •  "+direction,13,0xffffcf85),12);
        scriptView=heading(currentText(),textSize);scriptView.setLineSpacing(dp(6),1.08f);scriptView.setTextIsSelectable(true);add(panel,scriptView,12);
        if(index+1<segments.length()&&scene(index+1)==scene(index)){
            add(panel,txt(speaker(index+1)+"  •  NEXT",12,roleColor(speaker(index+1))),15);
            add(panel,txt(segments.optJSONObject(index+1).optString("text"),15,MUTED),3);
        }
        passageScroll.addView(panel,new ScrollView.LayoutParams(-1,-2));
        LinearLayout.LayoutParams passageParams=new LinearLayout.LayoutParams(-1,0,1);passageParams.topMargin=dp(6);root.addView(passageScroll,passageParams);

        // The primary actions immediately follow the text area and never scroll off-screen.
        recordButton=button("● Record dialogue",RED,Color.WHITE,this::toggleRecord);add(root,recordButton,7);
        LinearLayout actions=row();playButton=secondary("▶ Listen",this::listen);discardButton=secondary("Discard retake",this::discard);weighted(actions,playButton);weighted(actions,discardButton);add(root,actions,5);
        acceptButton=button("Accept & next line",ACCENT,BG,this::accept);add(root,acceptButton,5);

        // Keep feedback compact below the controls, with no large empty meter area.
        LinearLayout monitor=row();
        clock=heading("00:00",17);clock.setSingleLine(true);monitor.addView(clock,new LinearLayout.LayoutParams(-2,-2));
        level=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);level.setMax(100);level.setProgressTintList(ColorStateList.valueOf(ACCENT));level.setContentDescription("Microphone level");LinearLayout.LayoutParams mp=new LinearLayout.LayoutParams(0,dp(10),1);mp.leftMargin=dp(12);monitor.addView(level,mp);add(root,monitor,7);
        paceLabel=txt("",12,MUTED);paceLabel.setSingleLine(true);paceLabel.setEllipsize(android.text.TextUtils.TruncateAt.END);add(root,paceLabel,2);
        status=txt("",12,MUTED);status.setMaxLines(2);status.setEllipsize(android.text.TextUtils.TruncateAt.END);add(root,status,2);
        exportButton=null;
        setContentView(root);
        refresh();
    }
    private void recorderMenu(){
        if(recording||busy){toast("Stop or finish processing first");return;}
        String[] items={"Listen / export this recording group","Listen / export ready dialogue (all groups)","Play previous cue","Automatic previous cue: "+(autoCue?"ON":"OFF"),"Dialogue gap: "+gapMs+" ms","Export production package","Export current actor's script","Smaller text","Larger text","Target speaking pace","Project dashboard"};
        new AlertDialog.Builder(this).setTitle("Recording options").setItems(items,(d,w)->{
            switch(w){
                case 0:readyMenu(order,scopeLabel());break;
                case 1:chooseReadyScope();break;
                case 2:playCue();break;
                case 3:autoCue=!autoCue;safeSave();toast("Automatic cue "+(autoCue?"enabled":"disabled"));break;
                case 4:chooseGap();break;
                case 5:exportMenu();break;
                case 6:exportActorScript(speaker(index));break;
                case 7:adjustText(-2);break;
                case 8:adjustText(2);break;
                case 9:choosePace();break;
                case 10:safeSave();showDashboard();break;
            }
        }).show();
    }
    private void chooseGap(){
        int[] values={0,100,180,250,400,600,1000};
        String[] labels=new String[values.length];for(int i=0;i<values.length;i++)labels[i]=values[i]+" ms";
        new AlertDialog.Builder(this).setTitle("Added silence between lines").setItems(labels,(d,w)->{gapMs=values[w];safeSave();refresh();}).show();
    }
    private String ellipsize(String s,int n){return s.length()>n?s.substring(0,n-1)+"…":s;}
    private void adjustText(int delta){textSize=Math.max(17,Math.min(42,textSize+delta));scriptView.setTextSize(textSize);safeSave();}
    private void choosePace(){if(recording||busy)return;String[] items={"140 wpm","150 wpm","160 wpm","170 wpm","180 wpm"};new AlertDialog.Builder(this).setTitle("Target speaking pace").setItems(items,(d,w)->{targetWpm=140+10*w;safeSave();refresh();}).show();}
    private void jump(){
        if(recording||busy)return;String[] items=new String[order.size()];
        for(int k=0;k<order.size();k++){int i=order.get(k);JSONObject j=segments.optJSONObject(i);items[k]=(i+1)+". "+(isReady(i)?"✓ ":"○ ")+speaker(i)+": "+ellipsize(j.optString("text"),58);}
        new AlertDialog.Builder(this).setTitle("Jump to dialogue line").setItems(items,(d,w)->move(order.get(w))).show();
    }
    private void move(int to){
        if(recording||busy||to<0||to>=segments.length())return;releasePlayer();index=to;safeSave();showRecorder();
        if(autoCue&&index>0&&scene(index-1)==scene(index)&&isReady(index-1))playCue();
    }
    private void refresh(){
        if(!recordScreen||data==null||recordButton==null)return;
        boolean hasPending=!pending().isEmpty(),hasAccepted=!accepted().isEmpty(),locked=recording||busy;
        progress.setText("Line "+(pos()+1)+"/"+order.size()+"  •  Script #"+(index+1)+"  •  "+doneIn(order)+" accepted");
        paceLabel.setText(words(currentText())+" words  •  "+targetWpm+" wpm target  •  ~"+Math.max(1,Math.round(words(currentText())*60f/targetWpm))+" sec");
        recordButton.setText(recording?"■ Stop & save take":(hasPending||hasAccepted?"● Record a new take":"● Record dialogue"));
        recordButton.setEnabled(!busy);playButton.setEnabled(!locked&&(hasPending||hasAccepted));discardButton.setEnabled(!locked&&hasPending);acceptButton.setEnabled(!locked&&(hasPending||hasAccepted));prevButton.setEnabled(!locked&&pos()>0);nextButton.setEnabled(!locked&&pos()+1<order.size());if(exportButton!=null)exportButton.setEnabled(!locked&&countDone()==segments.length());
        status.setText(recording?"Recording your real voice…":busy?"Processing audio…":hasPending?"New take saved locally. Listen or accept.":hasAccepted?"Accepted take saved. You may record another.":"Ready to record. Keep your phone steady.");
        status.setTextColor(recording?RED:hasAccepted?ACCENT:MUTED);
    }
    private void toggleRecord(){if(busy)return;if(recording){stopRecording();return;}if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},MIC);return;}startRecording();}
    @Override public void onRequestPermissionsResult(int r,String[] p,int[] g){super.onRequestPermissionsResult(r,p,g);if(r==MIC&&g.length>0&&g[0]==PackageManager.PERMISSION_GRANTED&&recordScreen)startRecording();else if(r==MIC)toast("Microphone permission is required to record.");}
    private void startRecording(){
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},MIC);return;}
        releasePlayer();try{
            int min=AudioRecord.getMinBufferSize(WavEngine.RATE,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT);
            if(min<=0)throw new IOException("This device does not support 44.1 kHz mono recording");
            audio=new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,WavEngine.RATE,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,Math.max(min*2,8192));
            if(audio.getState()!=AudioRecord.STATE_INITIALIZED)throw new IOException("Could not initialize the microphone");
            activeFile=new File(project,index+"_"+System.currentTimeMillis()+".recording");final File file=activeFile;
            audio.startRecording();if(audio.getRecordingState()!=AudioRecord.RECORDSTATE_RECORDING)throw new IOException("Microphone did not start");
            final AudioRecord local=audio;recordingError=null;amplitude=0;recording=true;recordStart=SystemClock.elapsedRealtime();
            writer=new Thread(()->{
                try(FileOutputStream fos=new FileOutputStream(file);BufferedOutputStream o=new BufferedOutputStream(fos,32768)){
                    WavEngine.header(o,0);short[] buffer=new short[2048];byte[] bytes=new byte[buffer.length*2];
                    while(recording){
                        int n=local.read(buffer,0,buffer.length);if(n<0){if(recording)throw new IOException("Microphone read error "+n);break;}if(n==0)continue;
                        double sum=0;for(int i=0;i<n;i++){int v=buffer[i];bytes[i*2]=(byte)v;bytes[i*2+1]=(byte)(v>>8);sum+=(double)v*v;}
                        o.write(bytes,0,n*2);amplitude=(int)Math.min(100,Math.sqrt(sum/n)*100/6500);
                    }o.flush();fos.getFD().sync();
                }catch(IOException e){recordingError=e;ui.post(()->{if(recording)stopRecording();});}
                finally{try{if(file.length()>=44)WavEngine.finish(file);}catch(IOException e){recordingError=e;}}
            },"voice-writer");writer.start();refresh();ui.post(ticker);
        }catch(Exception ex){recording=false;releaseAudio();toast("Recording failed: "+ex.getMessage());refresh();}
    }
    private void releaseAudio(){if(audio!=null){try{audio.stop();}catch(Exception ignored){}try{audio.release();}catch(Exception ignored){}audio=null;}}
    private void stopRecording(){
        if(!recording)return;recording=false;busy=true;ui.removeCallbacks(ticker);refresh();
        final AudioRecord a=audio;final Thread t=writer;final File file=activeFile;final JSONObject segment=current();audio=null;writer=null;
        new Thread(()->{
            try{if(a!=null)try{a.stop();}catch(Exception ignored){}if(t!=null)t.join(5000);if(t!=null&&t.isAlive())throw new IOException("Recording is still finalizing");if(recordingError!=null)throw recordingError;
                if(WavEngine.samples(file)<WavEngine.RATE/10)throw new IOException("Take was too short");
                File dest=new File(file.getParentFile(),file.getName().replace(".recording",".wav"));if(!file.renameTo(dest))throw new IOException("Could not finalize take");
                ui.post(()->{try{segment.put("pending",dest.getName());safeSave();}catch(Exception ex){toast("Take saved, but project update failed");}busy=false;level.setProgress(0);refresh();});
            }catch(Exception ex){ui.post(()->{busy=false;toast("Recording interrupted: "+ex.getMessage()+". Existing accepted takes are safe.");refresh();});}
            finally{if(a!=null)try{a.release();}catch(Exception ignored){}}
        },"voice-finalizer").start();
    }
    private void listen(){if(recording||busy)return;String name=pending().isEmpty()?accepted():pending();if(name.isEmpty())return;playTakeFile(new File(project,name),"Playing "+speaker(index));}
    private void playTakeFile(File file,String label){
        releasePlayer();try{player=new MediaPlayer();player.setDataSource(file.getAbsolutePath());player.setOnCompletionListener(p->{releasePlayer();toast("Playback finished");});player.prepare();player.start();toast(label);}catch(Exception ex){releasePlayer();toast("Playback failed: "+ex.getMessage());}
    }
    private void releasePlayer(){if(player!=null){try{player.release();}catch(Exception ignored){}player=null;}if(previewFile!=null){previewFile.delete();previewFile=null;}}
    private void discard(){if(recording||busy||pending().isEmpty())return;releasePlayer();try{current().put("pending","");safeSave();refresh();toast("Retake discarded. Original recording is kept for backup.");}catch(Exception ex){toast("Could not discard");}}
    private void accept(){
        if(recording||busy)return;releasePlayer();
        try{
            if(!pending().isEmpty()){current().put("accepted",pending());current().put("pending","");}
            if(accepted().isEmpty()||!safeSave())return;
            int p=pos();if(p+1<order.size())move(order.get(p+1));else{showRecorder();toast(doneIn(order)==order.size()?"Recording group complete. Ready to listen or export.":"Some earlier lines still need a take.");}
        }catch(Exception ex){toast("Could not accept take");}
    }
    private void chooseReadyScope(){
        if(recording||busy||segments==null)return;
        ArrayList<String> labels=new ArrayList<>();ArrayList<ArrayList<Integer>> lists=new ArrayList<>();
        labels.add("Full screenplay");lists.add(indices("all",""));
        for(Map.Entry<String,ArrayList<Integer>> e:groups("scene").entrySet()){labels.add(sceneLabel(e.getValue().get(0)));lists.add(e.getValue());}
        for(Map.Entry<String,ArrayList<Integer>> e:groups("character").entrySet()){labels.add("Character: "+e.getKey());lists.add(e.getValue());}
        new AlertDialog.Builder(this).setTitle("Choose playback / export group").setItems(labels.toArray(new String[0]),(d,w)->readyMenu(lists.get(w),labels.get(w))).setNegativeButton("Cancel",null).show();
    }
    private String readyLabel(List<Integer> ids,String group){
        if(ids.size()==1)return group+" • Line "+(ids.get(0)+1);
        return group+" • "+ids.size()+" consecutive group lines (#"+(ids.get(0)+1)+"–"+(ids.get(ids.size()-1)+1)+")";
    }
    private void readyMenu(List<Integer> ids,String group){
        if(recording||busy||segments==null)return;
        boolean[] ready=new boolean[ids.size()];for(int i=0;i<ids.size();i++)ready[i]=isReady(ids.get(i));
        List<int[]> ranges=WavEngine.consecutiveRanges(ready);
        if(ranges.isEmpty()){toast("Accept at least one dialogue line first.");return;}
        ArrayList<ArrayList<Integer>> chunks=new ArrayList<>();ArrayList<String> labels=new ArrayList<>();
        for(int[] r:ranges){
            ArrayList<Integer> chunk=new ArrayList<>(ids.subList(r[0],r[1]+1));chunks.add(chunk);labels.add(readyLabel(chunk,group));
        }
        if(chunks.size()==1){readyActions(chunks.get(0),labels.get(0));return;}
        new AlertDialog.Builder(this).setTitle("Ready consecutive dialogue").setItems(labels.toArray(new String[0]),(d,w)->readyActions(chunks.get(w),labels.get(w))).setNegativeButton("Cancel",null).show();
    }
    private void readyActions(ArrayList<Integer> ids,String label){
        String[] actions={"Listen to combined audio","Export combined WAV"};
        new AlertDialog.Builder(this).setTitle(label).setItems(actions,(d,k)->{if(k==0)prepareReadyPreview(ids,label);else chooseReadyDestination(ids,label);}).setNegativeButton("Cancel",null).show();
    }
    private ArrayList<File> snapshotReady(List<Integer> ids)throws IOException{
        if(segments==null||project==null||ids.isEmpty())throw new IOException("Invalid dialogue selection");
        ArrayList<File> files=new ArrayList<>();
        for(int i:ids){if(i<0||i>=segments.length()||!isReady(i))throw new IOException("An unfinished line cannot be included.");files.add(new File(project,segments.optJSONObject(i).optString("accepted")));}
        return files;
    }
    private ArrayList<WavEngine.Part> analyzeReady(ArrayList<File> files,boolean clean)throws IOException{
        ArrayList<WavEngine.Part> parts=new ArrayList<>();
        for(File f:files)parts.add(WavEngine.analyze(f,clean,clean));
        return parts;
    }
    private int gapSamples(){return WavEngine.RATE*gapMs/1000;}
    private String safeName(String s){String a=s.replaceAll("[^a-zA-Z0-9 _-]","_").trim().replace(' ','_');return a.isEmpty()?"untitled":a.substring(0,Math.min(a.length(),80));}
    private void chooseReadyDestination(ArrayList<Integer> ids,String label){
        if(recording||busy)return;
        try{snapshotReady(ids);}catch(IOException ex){toast(ex.getMessage());return;}
        exportSelection=new ArrayList<>(ids);exportLabel=label;
        Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("audio/wav");i.putExtra(Intent.EXTRA_TITLE,safeName(label)+".wav");startActivityForResult(i,EXPORT_READY);
    }
    private void exportReady(Uri uri,List<Integer> ids,boolean clean){
        if(recording||busy)return;
        final ArrayList<File> files;try{files=snapshotReady(ids);}catch(IOException ex){toast(ex.getMessage());return;}
        final int gap=gapSamples();releasePlayer();busy=true;refresh();
        new Thread(()->{
            try{
                ArrayList<WavEngine.Part> parts=analyzeReady(files,clean);
                try(OutputStream raw=getContentResolver().openOutputStream(uri,"w")){if(raw==null)throw new IOException("Could not open destination");WavEngine.assemble(parts,raw,gap);}
                ui.post(()->{busy=false;refresh();toast("Combined WAV exported.");});
            }catch(Exception ex){ui.post(()->{busy=false;refresh();toast("Export failed: "+ex.getMessage());});}
        },"ready-export").start();
    }
    private void prepareReadyPreview(List<Integer> ids,String label){
        if(recording||busy)return;
        final ArrayList<File> files;try{files=snapshotReady(ids);}catch(IOException ex){toast(ex.getMessage());return;}
        final int gap=gapSamples();releasePlayer();busy=true;refresh();toast("Preparing combined audio…");
        new Thread(()->{
            File temp=null;
            try{
                temp=File.createTempFile("ready-preview-",".wav",getCacheDir());
                ArrayList<WavEngine.Part> parts=analyzeReady(files,true);
                try(OutputStream out=new FileOutputStream(temp)){WavEngine.assemble(parts,out,gap);}
                final File completed=temp;
                ui.post(()->{busy=false;refresh();if(!foreground||isFinishing()||isDestroyed()||project==null){completed.delete();return;}playReadyPreview(completed,label);});
            }catch(Exception ex){if(temp!=null)temp.delete();ui.post(()->{busy=false;refresh();toast("Preview failed: "+ex.getMessage());});}
        },"ready-preview").start();
    }
    private String playbackTime(int ms){
        int s=Math.max(0,ms/1000);
        return String.format(Locale.US,"%02d:%02d",s/60,s%60);
    }
    private void playReadyPreview(File file,String label){
        releasePlayer();
        previewFile=file;
        try{
            final MediaPlayer p=new MediaPlayer();player=p;
            p.setDataSource(file.getAbsolutePath());p.prepare();
            final int duration=p.getDuration();
            LinearLayout panel=column();panel.setPadding(dp(20),dp(12),dp(20),dp(8));
            TextView info=txt("Combined clean audio • accepted takes only",14,FG);add(panel,info,0);
            final TextView time=heading("00:00 / "+playbackTime(duration),17);add(panel,time,12);
            final SeekBar seek=new SeekBar(this);seek.setMax(Math.max(1,duration));seek.setContentDescription("Seek combined recording");add(panel,seek,4);
            final Button toggle=button("Pause",ACCENT,BG,()->{});add(panel,toggle,8);
            final AlertDialog dialog=new AlertDialog.Builder(this).setTitle(label).setView(panel).setPositiveButton("Close",null).create();
            previewDialog=dialog;
            final boolean[] dragging={false};
            toggle.setOnClickListener(v->{
                if(player!=p)return;
                try{if(p.isPlaying()){p.pause();toggle.setText("Play");}else{if(p.getCurrentPosition()>=duration-100)p.seekTo(0);p.start();toggle.setText("Pause");}}catch(Exception ex){toast("Playback error");dialog.dismiss();}
            });
            seek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
                public void onProgressChanged(SeekBar bar,int value,boolean user){if(user)time.setText(playbackTime(value)+" / "+playbackTime(duration));}
                public void onStartTrackingTouch(SeekBar bar){dragging[0]=true;}
                public void onStopTrackingTouch(SeekBar bar){dragging[0]=false;if(player==p)try{p.seekTo(bar.getProgress());}catch(Exception ignored){}}
            });
            final Runnable poll=new Runnable(){public void run(){
                if(player!=p||!dialog.isShowing())return;
                try{if(!dragging[0]){int pos=p.getCurrentPosition();seek.setProgress(pos);time.setText(playbackTime(pos)+" / "+playbackTime(duration));}ui.postDelayed(this,250);}catch(Exception ignored){}
            }};
            p.setOnCompletionListener(done->{if(player==p){toggle.setText("Replay");seek.setProgress(duration);time.setText(playbackTime(duration)+" / "+playbackTime(duration));}});
            p.setOnErrorListener((mp,what,extra)->{toast("Playback error");dialog.dismiss();return true;});
            dialog.setOnDismissListener(d->{ui.removeCallbacks(poll);if(previewDialog==dialog)previewDialog=null;if(player==p)releasePlayer();});
            dialog.show();p.start();ui.post(poll);
        }catch(Exception ex){if(previewDialog!=null)previewDialog.dismiss();releasePlayer();toast("Playback failed: "+ex.getMessage());}
    }
    private void exportMenu(){
        if(recording||busy)return;if(countDone()==0){toast("Accept at least one dialogue line first");return;}
        boolean all=countDone()==segments.length();
        String[] options=all?new String[]{"Full film dialogue WAV","Production ZIP — scenes, actors, individual lines"}:new String[]{"Partial production ZIP — accepted individual lines and completed groups"};
        new AlertDialog.Builder(this).setTitle(all?"Export completed film":"Export recording progress").setItems(options,(d,w)->{
            boolean zip=!all||w==1;Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType(zip?"application/zip":"audio/wav");i.putExtra(Intent.EXTRA_TITLE,safeName(data.optString("title"))+(zip?"_production.zip":"_dialogue.wav"));startActivityForResult(i,zip?EXPORT_ZIP:EXPORT_WAV);
        }).show();
    }
    @Override protected void onActivityResult(int req,int result,Intent i){
        super.onActivityResult(req,result,i);if(result!=RESULT_OK||i==null||i.getData()==null)return;
        Uri u=i.getData();
        if(req==IMPORT){
            try(InputStream in=getContentResolver().openInputStream(u)){if(in==null)throw new IOException("Unable to open document");scriptInput.setText(new String(readBytes(in,1000000),StandardCharsets.UTF_8));}
            catch(Exception ex){toast("Import failed: "+ex.getMessage());}
        }else if(req==EXPORT_ACTOR){
            try(OutputStream out=getContentResolver().openOutputStream(u,"w")){if(out==null)throw new IOException("Unable to open destination");out.write(actorScript.getBytes(StandardCharsets.UTF_8));toast("Actor script exported.");}catch(Exception ex){toast("Export failed: "+ex.getMessage());}
        }else if(req==EXPORT_READY){
            final ArrayList<Integer> selected=new ArrayList<>(exportSelection);
            new AlertDialog.Builder(this).setTitle("Export ready dialogue").setMessage("Clean trims quiet edges and balances volume. Natural keeps full accepted takes. Both use your selected dialogue gap.").setPositiveButton("Clean",(d,w)->exportReady(u,selected,true)).setNeutralButton("Natural",(d,w)->exportReady(u,selected,false)).setNegativeButton("Cancel",null).show();
        }else if(req==EXPORT_WAV||req==EXPORT_ZIP){
            new AlertDialog.Builder(this).setTitle("Audio finishing").setMessage("Clean trims quiet edges and balances each take. Natural preserves full takes. Both use your selected gap. Partial packs contain no misleading full-film mix.").setPositiveButton("Clean",(d,w)->export(u,req==EXPORT_ZIP,true)).setNeutralButton("Natural",(d,w)->export(u,req==EXPORT_ZIP,false)).setNegativeButton("Cancel",null).show();
        }
    }
    private String quote(String s){return "\""+s.replace("\"","\"\"")+"\"";}
    private void zipWav(ZipOutputStream z,String name,List<WavEngine.Part> parts,int gap)throws IOException{z.putNextEntry(new ZipEntry(name));WavEngine.assemble(parts,z,gap);z.closeEntry();}
    private List<WavEngine.Part> pickParts(List<Integer> ids,Map<Integer,WavEngine.Part> parts){
        ArrayList<WavEngine.Part> out=new ArrayList<>();for(int i:ids){WavEngine.Part p=parts.get(i);if(p==null)return Collections.emptyList();out.add(p);}return out;
    }
    private void copyRaw(ZipOutputStream z,String name,File file)throws IOException{
        z.putNextEntry(new ZipEntry(name));try(InputStream in=new BufferedInputStream(new FileInputStream(file))){byte[] buf=new byte[65536];int n;while((n=in.read(buf))!=-1)z.write(buf,0,n);}z.closeEntry();
    }
    private void export(Uri uri,boolean zip,boolean clean){
        if(busy||recording||project==null)return;
        final File dir=project;final String title=data.optString("title"),script=data.optString("script");final JSONArray list=segments;
        final LinkedHashMap<String,ArrayList<Integer>> scenes=groups("scene"),characters=groups("character");
        final int gap=gapSamples();releasePlayer();busy=true;refresh();toast("Preparing production export…");
        new Thread(()->{
            try{
                Map<Integer,WavEngine.Part> parts=new LinkedHashMap<>();
                for(int i=0;i<list.length();i++){
                    JSONObject j=list.getJSONObject(i);String name=j.optString("accepted");File f=new File(dir,name);
                    if(!name.isEmpty()&&f.isFile()&&WavEngine.samples(f)>0)parts.put(i,WavEngine.analyze(f,clean,clean));
                }
                if(parts.isEmpty())throw new IOException("No accepted dialogue.");
                boolean all=parts.size()==list.length();if(!zip&&!all)throw new IOException("Complete every line first.");
                try(OutputStream raw=getContentResolver().openOutputStream(uri,"w")){
                    if(raw==null)throw new IOException("Could not open destination");
                    if(!zip)WavEngine.assemble(new ArrayList<>(parts.values()),raw,gap);
                    else try(ZipOutputStream z=new ZipOutputStream(new BufferedOutputStream(raw))){
                        if(all)zipWav(z,"full_movie_dialogue.wav",new ArrayList<>(parts.values()),gap);
                        entry(z,"screenplay.txt",script);
                        JSONObject manifest=new JSONObject();manifest.put("title",title);manifest.put("complete",all);manifest.put("gap_ms",gap*1000/WavEngine.RATE);manifest.put("clean",clean);manifest.put("sample_rate",WavEngine.RATE);
                        JSONArray lines=new JSONArray();StringBuilder csv=new StringBuilder("line,scene,character,status,full_movie_start_seconds,full_movie_end_seconds,duration_seconds,dialogue,acting_direction,file\n"),srt=new StringBuilder();long cursor=0;
                        for(int i=0;i<list.length();i++){
                            JSONObject j=list.getJSONObject(i);JSONObject line=new JSONObject();line.put("line",i+1);line.put("scene",j.optInt("scene")+1);line.put("scene_label",j.optString("sceneLabel"));line.put("character",j.optString("speaker"));line.put("dialogue",j.optString("text"));line.put("direction",j.optString("direction"));line.put("context",j.optString("context"));
                            WavEngine.Part p=parts.get(i);boolean ready=p!=null;line.put("accepted",ready);
                            String name=ready?String.format(Locale.US,"individual/S%03d_D%04d_%s.wav",j.optInt("scene")+1,i+1,safeName(j.optString("speaker"))):"";
                            long end=ready?cursor+p.length():cursor;
                            if(ready){
                                zipWav(z,name,Collections.singletonList(p),0);line.put("audio_file",name);line.put("duration_seconds",p.length()/(double)WavEngine.RATE);
                                if(all){line.put("start_seconds",cursor/(double)WavEngine.RATE);line.put("end_seconds",end/(double)WavEngine.RATE);srt.append(i+1).append('\n').append(WavEngine.timestamp(cursor)).append(" --> ").append(WavEngine.timestamp(end)).append('\n').append(j.optString("text")).append("\n\n");}
                            }
                            csv.append(i+1).append(',').append(j.optInt("scene")+1).append(',').append(quote(j.optString("speaker"))).append(',').append(ready?"accepted":"missing").append(',').append(all?WavEngine.seconds(cursor):"").append(',').append(all?WavEngine.seconds(end):"").append(',').append(ready?WavEngine.seconds(p.length()):"").append(',').append(quote(j.optString("text"))).append(',').append(quote(j.optString("direction"))).append(',').append(quote(name)).append('\n');
                            lines.put(line);if(ready&&all)cursor=end+gap;
                        }
                        manifest.put("lines",lines);JSONArray groupFiles=new JSONArray();
                        for(Map.Entry<String,ArrayList<Integer>> e:scenes.entrySet()){
                            List<WavEngine.Part> group=pickParts(e.getValue(),parts);if(group.isEmpty())continue;
                            String name=String.format(Locale.US,"scenes/Scene_%03d.wav",Integer.parseInt(e.getKey())+1);zipWav(z,name,group,gap);groupFiles.put(name);
                        }
                        int characterNo=0;for(Map.Entry<String,ArrayList<Integer>> e:characters.entrySet()){
                            characterNo++;List<WavEngine.Part> group=pickParts(e.getValue(),parts);if(group.isEmpty())continue;
                            String name=String.format(Locale.US,"characters/%02d_%s.wav",characterNo,safeName(e.getKey()));zipWav(z,name,group,gap);groupFiles.put(name);
                        }
                        manifest.put("complete_group_files",groupFiles);
                        entry(z,"dialogue_manifest.json",manifest.toString(2));entry(z,"dialogue_timestamps.csv",csv.toString());if(all)entry(z,"dialogue_timing_draft.srt",srt.toString());
                        entry(z,"README.txt","Dialogue Studio production package.\nAccepted original microphone takes are included as individual WAVs. Complete scenes and character tracks are assembled in screenplay order. A full-movie WAV and full timeline are included only when every line is accepted. The character tracks intentionally omit other characters. Internal dramatic pauses are preserved. SRT is draft line-level timing. No recordings are uploaded by the app.");
                        File[] originals=dir.listFiles((d,n)->n.endsWith(".wav"));if(originals!=null)for(File f:originals)copyRaw(z,"raw_takes/"+f.getName(),f);
                    }
                }
                ui.post(()->{busy=false;refresh();toast("Production export saved.");});
            }catch(Exception ex){ui.post(()->{busy=false;refresh();toast("Export failed: "+ex.getMessage());});}
        },"dialogue-export").start();
    }
    private void entry(ZipOutputStream z,String name,String text)throws IOException{z.putNextEntry(new ZipEntry(name));z.write(text.getBytes(StandardCharsets.UTF_8));z.closeEntry();}
    private void toast(String s){Toast.makeText(this,s,Toast.LENGTH_LONG).show();}
    @Override protected void onStart(){super.onStart();foreground=true;}
    @Override protected void onStop(){foreground=false;if(recording)stopRecording();if(previewDialog!=null)previewDialog.dismiss();releasePlayer();super.onStop();}
    @Override public void onBackPressed(){if(recording||busy){toast("Stop or finish processing first");return;}if(recordScreen){safeSave();showDashboard();}else if(dashboardScreen){safeSave();showLibrary();}else if(titleInput!=null&&scriptInput!=null&&project==null){titleInput=null;scriptInput=null;showLibrary();}else super.onBackPressed();}
}
