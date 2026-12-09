package com.storytelling.studio;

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
    private static final int IMPORT=101, EXPORT_WAV=102, EXPORT_ZIP=103, MIC=104, EXPORT_READY=105;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private File folder,project;private JSONObject data;private JSONArray segments;private int index=0;
    private LinearLayout root,body;private TextView status,meter,clock,progress,scriptView,paceLabel;private ProgressBar level;
    private Button recordButton,acceptButton,playButton,discardButton,prevButton,nextButton,exportButton;
    private EditText titleInput,scriptInput;private MediaPlayer player;
    private int readyFrom=-1,readyTo=-1;private File previewFile;private AlertDialog previewDialog;private boolean foreground=false;
    private AudioRecord audio;private Thread writer;private volatile boolean recording=false;private volatile int amplitude=0;private volatile IOException recordingError;
    private File activeFile;private long recordStart;private boolean busy=false,recordScreen=false;private int targetWpm=160,textSize=25;
    private final Runnable ticker=new Runnable(){public void run(){
        if(recording&&recordScreen){long sec=(SystemClock.elapsedRealtime()-recordStart)/1000;clock.setText(String.format(Locale.US,"%02d:%02d",sec/60,sec%60));level.setProgress(amplitude);int w=words(currentText());paceLabel.setText("Target: "+targetWpm+" wpm  •  "+Math.max(1,Math.round(w*60f/targetWpm))+" s for this passage");ui.postDelayed(this,150);}
    }};
    @Override public void onCreate(Bundle b){super.onCreate(b);getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);folder=new File(getFilesDir(),"stories");folder.mkdirs();showLibrary();}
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
        add(root,txt("STORYTELLING  /  STUDIO",12,ACCENT),0);add(root,heading(name,27),5);add(root,txt(caption,14,MUTED),4);
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(false);body=column();scroll.addView(body);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,0,1);p.topMargin=dp(12);root.addView(scroll,p);setContentView(root);
    }
    private void showLibrary(){
        releasePlayer();recordScreen=false;project=null;data=null;segments=null;init("Your stories","Private, offline voice recording");
        add(body,button("+ New story",ACCENT,BG,this::showNew),8);File[] files=folder.listFiles(File::isDirectory);
        if(files==null||files.length==0){add(body,txt("No projects yet. Create a story, paste your script and record one passage at a time.",17,MUTED),22);return;}
        Arrays.sort(files,(a,b)->Long.compare(b.lastModified(),a.lastModified()));
        for(File f:files){try{JSONObject j=read(f);JSONArray a=j.getJSONArray("segments");int done=0;for(int k=0;k<a.length();k++)if(!a.getJSONObject(k).optString("accepted","").isEmpty())done++;
            LinearLayout card=column();card.setBackground(bg(PANEL,16));card.setPadding(dp(16),dp(12),dp(16),dp(12));add(card,heading(j.optString("title","Untitled"),20),0);add(card,txt(done+" / "+a.length()+" passages accepted",14,MUTED),6);
            LinearLayout r=row();weighted(r,button("Open",ACCENT,BG,()->open(f)));weighted(r,secondary("Delete",()->new AlertDialog.Builder(this).setTitle("Delete story?").setMessage("This permanently removes local audio and script. Export a backup first.").setNegativeButton("Cancel",null).setPositiveButton("Delete",(d,w)->{delete(f);showLibrary();}).show()));add(card,r,12);add(body,card,12);
        }catch(Exception ex){add(body,txt("A project could not be opened: "+f.getName(),14,RED),10);}}
    }
    private static void delete(File f){File[] kids=f.listFiles();if(kids!=null)for(File k:kids)delete(k);f.delete();}
    private void showNew(){
        init("New story","Paste a script or import a plain-text file.");
        titleInput=new EditText(this);titleInput.setSingleLine(true);titleInput.setHint("Story title");titleInput.setTextColor(FG);titleInput.setHintTextColor(MUTED);titleInput.setBackground(bg(PANEL,12));titleInput.setPadding(dp(14),dp(12),dp(14),dp(12));add(body,titleInput,8);
        add(body,secondary("Import TXT or Markdown",()->{Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.setType("*/*");i.addCategory(Intent.CATEGORY_OPENABLE);startActivityForResult(i,IMPORT);}),12);
        scriptInput=new EditText(this);scriptInput.setGravity(Gravity.TOP);scriptInput.setTextColor(FG);scriptInput.setHintTextColor(MUTED);scriptInput.setTextSize(17);scriptInput.setHint("Paste your full story here...");scriptInput.setMinLines(10);scriptInput.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE|android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);scriptInput.setBackground(bg(PANEL,12));scriptInput.setPadding(dp(14),dp(12),dp(14),dp(12));add(body,scriptInput,12);
        add(body,button("Create recording project",ACCENT,BG,this::createProject),16);add(body,secondary("Back to stories",this::showLibrary),8);
    }
    static int words(String s){return s.trim().isEmpty()?0:s.trim().split("\\s+").length;}
    static List<String> split(String s){
        ArrayList<String> out=new ArrayList<>();
        for(String p:s.trim().split("\\n\\s*\\n")){
            StringBuilder chunk=new StringBuilder();
            for(String sentence:p.trim().split("(?<=[.!?…])\\s+|\\n+")){
                for(String part:sentence.trim().split("\\s+")){
                    if(part.isEmpty())continue;
                    if(words(chunk.toString())>=48){out.add(chunk.toString());chunk.setLength(0);}
                    if(chunk.length()>0)chunk.append(' ');chunk.append(part);
                }
                if(words(chunk.toString())>=24){out.add(chunk.toString());chunk.setLength(0);}
            }
            if(chunk.length()>0)out.add(chunk.toString());
        }
        return out;
    }
    private void createProject(){
        String title=titleInput.getText().toString().trim(),script=scriptInput.getText().toString().trim();
        if(script.isEmpty()){toast("Paste or import a story first");return;}if(script.length()>1000000){toast("Use a script smaller than 1 MB");return;}if(title.isEmpty())title="Untitled story";
        try{
            project=new File(folder,UUID.randomUUID().toString());if(!project.mkdirs())throw new IOException("Unable to create project");
            data=new JSONObject();data.put("title",title);data.put("script",script);data.put("position",0);data.put("targetWpm",160);data.put("textSize",25);
            segments=new JSONArray();for(String p:split(script)){JSONObject j=new JSONObject();j.put("text",p);j.put("accepted","");j.put("pending","");segments.put(j);}data.put("segments",segments);index=0;save();showRecorder();
        }catch(Exception ex){toast("Could not create project: "+ex.getMessage());}
    }
    private static JSONObject read(File f)throws Exception{try(InputStream in=new FileInputStream(new File(f,"project.json"))){return new JSONObject(new String(readBytes(in,3000000),StandardCharsets.UTF_8));}}
    private static byte[] readBytes(InputStream in,int max)throws IOException{ByteArrayOutputStream b=new ByteArrayOutputStream();byte[] a=new byte[8192];int n;while((n=in.read(a))!=-1){if(b.size()+n>max)throw new IOException("File is too large");b.write(a,0,n);}return b.toByteArray();}
    private void save()throws Exception{
        data.put("position",index);data.put("targetWpm",targetWpm);data.put("textSize",textSize);
        File temp=new File(project,"project.json.tmp");try(FileOutputStream o=new FileOutputStream(temp)){o.write(data.toString().getBytes(StandardCharsets.UTF_8));o.getFD().sync();}
        if(!temp.renameTo(new File(project,"project.json")))throw new IOException("Could not save project");
    }
    private boolean safeSave(){try{save();return true;}catch(Exception ex){toast("Save failed: "+ex.getMessage());return false;}}
    private void open(File f){try{project=f;data=read(f);segments=data.getJSONArray("segments");index=Math.max(0,Math.min(segments.length()-1,data.optInt("position",0)));targetWpm=data.optInt("targetWpm",160);textSize=data.optInt("textSize",25);recover();showRecorder();}catch(Exception ex){toast("Could not open project: "+ex.getMessage());}}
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
    private int countDone(){int n=0;for(int i=0;i<segments.length();i++)if(!segments.optJSONObject(i).optString("accepted","").isEmpty())n++;return n;}
    private void showRecorder(){
        recordScreen=true;
        // Recording controls are fixed to the screen; only the passage panel scrolls.
        root=column();root.setBackgroundColor(BG);root.setPadding(dp(12),dp(8),dp(12),dp(8));
        root.setOnApplyWindowInsetsListener((v,in)->{
            v.setPadding(dp(12)+in.getSystemWindowInsetLeft(),dp(8)+in.getSystemWindowInsetTop(),dp(12)+in.getSystemWindowInsetRight(),dp(8)+in.getSystemWindowInsetBottom());
            return in.consumeSystemWindowInsets();
        });
        getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);
        LinearLayout header=row();
        LinearLayout labels=column();
        TextView storyTitle=heading(data.optString("title"),20);storyTitle.setSingleLine(true);storyTitle.setEllipsize(android.text.TextUtils.TruncateAt.END);
        add(labels,storyTitle,0);
        progress=txt("",13,ACCENT);progress.setSingleLine(true);progress.setEllipsize(android.text.TextUtils.TruncateAt.END);add(labels,progress,3);
        header.addView(labels,new LinearLayout.LayoutParams(0,-2,1));
        Button more=secondary("More ⋮",this::recorderMenu);more.setMinWidth(dp(68));more.setMinHeight(dp(44));
        header.addView(more,new LinearLayout.LayoutParams(-2,-2));
        add(root,header,0);
        ProgressBar completion=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);completion.setMax(segments.length());completion.setProgress(countDone());completion.setProgressTintList(ColorStateList.valueOf(ACCENT));add(root,completion,3);
        LinearLayout nav=row();prevButton=secondary("‹ Previous",()->move(index-1));nextButton=secondary("Next ›",()->move(index+1));
        weighted(nav,prevButton);weighted(nav,secondary("Jump",this::jump));weighted(nav,nextButton);add(root,nav,4);

        ScrollView passageScroll=new ScrollView(this);
        passageScroll.setFillViewport(true);
        passageScroll.setVerticalScrollBarEnabled(true);
        passageScroll.setBackground(bg(PANEL,16));
        LinearLayout panel=column();panel.setPadding(dp(16),dp(14),dp(16),dp(14));
        if(index>0)add(panel,txt("PREVIOUS  •  "+ellipsize(segments.optJSONObject(index-1).optString("text"),85),12,MUTED),0);
        scriptView=heading(currentText(),textSize);scriptView.setLineSpacing(dp(6),1.08f);scriptView.setTextIsSelectable(true);add(panel,scriptView,index>0?12:0);
        if(index+1<segments.length())add(panel,txt("NEXT  •  "+ellipsize(segments.optJSONObject(index+1).optString("text"),85),12,MUTED),14);
        passageScroll.addView(panel,new ScrollView.LayoutParams(-1,-2));
        LinearLayout.LayoutParams passageParams=new LinearLayout.LayoutParams(-1,0,1);passageParams.topMargin=dp(6);root.addView(passageScroll,passageParams);

        // The primary actions immediately follow the text area and never scroll off-screen.
        recordButton=button("● Record passage",RED,Color.WHITE,this::toggleRecord);add(root,recordButton,7);
        LinearLayout actions=row();playButton=secondary("▶ Listen",this::listen);discardButton=secondary("Discard retake",this::discard);weighted(actions,playButton);weighted(actions,discardButton);add(root,actions,5);
        acceptButton=button("Accept & next",ACCENT,BG,this::accept);add(root,acceptButton,5);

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
        String[] items={"Listen / export ready passages","Export completed story / production pack","Smaller text","Larger text","Target narration pace","Save & return to stories"};
        new AlertDialog.Builder(this).setTitle("Recording options").setItems(items,(d,w)->{
            switch(w){
                case 0:readyMenu();break;
                case 1:exportMenu();break;
                case 2:adjustText(-2);break;
                case 3:adjustText(2);break;
                case 4:choosePace();break;
                case 5:safeSave();showLibrary();break;
            }
        }).show();
    }
    private String ellipsize(String s,int n){return s.length()>n?s.substring(0,n-1)+"…":s;}
    private void adjustText(int delta){textSize=Math.max(17,Math.min(42,textSize+delta));scriptView.setTextSize(textSize);safeSave();}
    private void choosePace(){if(recording||busy)return;String[] items={"140 wpm","150 wpm","160 wpm","170 wpm","180 wpm"};new AlertDialog.Builder(this).setTitle("Target narration pace").setItems(items,(d,w)->{targetWpm=140+10*w;safeSave();refresh();}).show();}
    private void jump(){if(recording||busy)return;String[] items=new String[segments.length()];for(int i=0;i<items.length;i++){JSONObject j=segments.optJSONObject(i);items[i]=(i+1)+". "+(j.optString("accepted").isEmpty()?"○ ":"✓ ")+ellipsize(j.optString("text"),65);}new AlertDialog.Builder(this).setTitle("Jump to passage").setItems(items,(d,w)->move(w)).show();}
    private void move(int to){if(recording||busy||to<0||to>=segments.length())return;releasePlayer();index=to;safeSave();showRecorder();}
    private void refresh(){
        if(!recordScreen||data==null||recordButton==null)return;
        boolean hasPending=!pending().isEmpty(),hasAccepted=!accepted().isEmpty(),locked=recording||busy;
        progress.setText("Passage "+(index+1)+" of "+segments.length()+"  •  "+countDone()+" accepted");
        paceLabel.setText(words(currentText())+" words  •  "+targetWpm+" wpm target  •  ~"+Math.max(1,Math.round(words(currentText())*60f/targetWpm))+" sec");
        recordButton.setText(recording?"■ Stop & save take":(hasPending||hasAccepted?"● Record a new take":"● Record passage"));
        recordButton.setEnabled(!busy);playButton.setEnabled(!locked&&(hasPending||hasAccepted));discardButton.setEnabled(!locked&&hasPending);acceptButton.setEnabled(!locked&&(hasPending||hasAccepted));prevButton.setEnabled(!locked&&index>0);nextButton.setEnabled(!locked&&index+1<segments.length());if(exportButton!=null)exportButton.setEnabled(!locked&&countDone()==segments.length());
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
                if(WavEngine.samples(file)<WavEngine.RATE/5)throw new IOException("Take was too short");
                File dest=new File(file.getParentFile(),file.getName().replace(".recording",".wav"));if(!file.renameTo(dest))throw new IOException("Could not finalize take");
                ui.post(()->{try{segment.put("pending",dest.getName());safeSave();}catch(Exception ex){toast("Take saved, but project update failed");}busy=false;level.setProgress(0);refresh();});
            }catch(Exception ex){ui.post(()->{busy=false;toast("Recording interrupted: "+ex.getMessage()+". Existing accepted takes are safe.");refresh();});}
            finally{if(a!=null)try{a.release();}catch(Exception ignored){}}
        },"voice-finalizer").start();
    }
    private void listen(){if(recording||busy)return;String name=pending().isEmpty()?accepted():pending();if(name.isEmpty())return;releasePlayer();try{player=new MediaPlayer();player.setDataSource(new File(project,name).getAbsolutePath());player.setOnCompletionListener(p->{releasePlayer();toast("Playback finished");});player.prepare();player.start();toast("Playing recorded take");}catch(Exception ex){releasePlayer();toast("Playback failed: "+ex.getMessage());}}
    private void releasePlayer(){if(player!=null){try{player.release();}catch(Exception ignored){}player=null;}if(previewFile!=null){previewFile.delete();previewFile=null;}}
    private void discard(){if(recording||busy||pending().isEmpty())return;releasePlayer();try{current().put("pending","");safeSave();refresh();toast("Retake discarded. Original recording is kept for backup.");}catch(Exception ex){toast("Could not discard");}}
    private void accept(){if(recording||busy)return;releasePlayer();try{if(!pending().isEmpty()){current().put("accepted",pending());current().put("pending","");}if(accepted().isEmpty())return;if(!safeSave())return;if(index+1<segments.length())move(index+1);else{showRecorder();toast(countDone()==segments.length()?"All passages complete. Ready to export.":"Some earlier passages still need a take.");}}catch(Exception ex){toast("Could not accept take");}}
    private String readyLabel(int from,int to){
        return from==to?"Passage "+(from+1):"Passages "+(from+1)+"–"+(to+1);
    }
    private boolean[] readyFlags(){
        boolean[] flags=new boolean[segments.length()];
        for(int i=0;i<flags.length;i++){
            String name=segments.optJSONObject(i).optString("accepted","");
            flags[i]=!name.isEmpty()&&new File(project,name).isFile()&&WavEngine.samples(new File(project,name))>0;
        }
        return flags;
    }
    private void readyMenu(){
        if(recording||busy||segments==null)return;
        List<int[]> ranges=WavEngine.consecutiveRanges(readyFlags());
        if(ranges.isEmpty()){toast("Accept at least one recorded passage first.");return;}
        if(ranges.size()==1){int[] r=ranges.get(0);readyActions(r[0],r[1]);return;}
        String[] labels=new String[ranges.size()];
        for(int k=0;k<ranges.size();k++){int[] r=ranges.get(k);labels[k]=readyLabel(r[0],r[1])+"  •  "+(r[1]-r[0]+1)+" ready";}
        new AlertDialog.Builder(this).setTitle("Ready consecutive passages").setItems(labels,(d,k)->{int[] r=ranges.get(k);readyActions(r[0],r[1]);}).setNegativeButton("Cancel",null).show();
    }
    private void readyActions(int from,int to){
        String[] actions={"Listen to combined audio","Export combined WAV"};
        new AlertDialog.Builder(this).setTitle(readyLabel(from,to)+" • ready")
            .setItems(actions,(d,k)->{if(k==0)prepareReadyPreview(from,to);else chooseReadyDestination(from,to);})
            .setNegativeButton("Cancel",null).show();
    }
    private ArrayList<File> snapshotReady(int from,int to)throws IOException{
        if(segments==null||project==null||from<0||to<from||to>=segments.length())throw new IOException("Invalid passage range");
        boolean[] flags=readyFlags();
        ArrayList<File> files=new ArrayList<>();
        for(int i=from;i<=to;i++){
            if(!flags[i])throw new IOException("Passage "+(i+1)+" is not accepted. Unfinished gaps cannot be combined.");
            files.add(new File(project,segments.optJSONObject(i).optString("accepted")));
        }
        return files;
    }
    private ArrayList<WavEngine.Part> analyzeReady(ArrayList<File> files,boolean clean)throws IOException{
        ArrayList<WavEngine.Part> parts=new ArrayList<>();
        for(File f:files)parts.add(WavEngine.analyze(f,clean,clean));
        return parts;
    }
    private void chooseReadyDestination(int from,int to){
        if(recording||busy)return;
        try{snapshotReady(from,to);}catch(IOException ex){toast(ex.getMessage());return;}
        readyFrom=from;readyTo=to;
        Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("audio/wav");
        String title=data.optString("title").replaceAll("[^a-zA-Z0-9 _-]","_");
        i.putExtra(Intent.EXTRA_TITLE,title+"_passages_"+(from+1)+"-"+(to+1)+".wav");
        startActivityForResult(i,EXPORT_READY);
    }
    private void exportReady(Uri uri,int from,int to,boolean clean){
        if(recording||busy)return;
        final ArrayList<File> files;
        try{files=snapshotReady(from,to);}catch(IOException ex){toast(ex.getMessage());return;}
        releasePlayer();busy=true;refresh();
        new Thread(()->{
            try{
                ArrayList<WavEngine.Part> parts=analyzeReady(files,clean);
                try(OutputStream raw=getContentResolver().openOutputStream(uri,"w")){
                    if(raw==null)throw new IOException("Could not open destination");
                    WavEngine.assemble(parts,raw);
                }
                ui.post(()->{busy=false;refresh();toast(readyLabel(from,to)+" exported as one WAV.");});
            }catch(Exception ex){ui.post(()->{busy=false;refresh();toast("Export failed: "+ex.getMessage());});}
        },"ready-export").start();
    }
    private void prepareReadyPreview(int from,int to){
        if(recording||busy)return;
        final ArrayList<File> files;
        try{files=snapshotReady(from,to);}catch(IOException ex){toast(ex.getMessage());return;}
        releasePlayer();busy=true;refresh();toast("Preparing combined audio…");
        new Thread(()->{
            File temp=null;
            try{
                temp=File.createTempFile("ready-preview-",".wav",getCacheDir());
                ArrayList<WavEngine.Part> parts=analyzeReady(files,true);
                try(OutputStream out=new FileOutputStream(temp)){WavEngine.assemble(parts,out);}
                final File completed=temp;
                ui.post(()->{
                    busy=false;refresh();
                    if(!foreground||isFinishing()||isDestroyed()||!recordScreen){completed.delete();return;}
                    playReadyPreview(completed,from,to);
                });
            }catch(Exception ex){
                if(temp!=null)temp.delete();
                ui.post(()->{busy=false;refresh();toast("Preview failed: "+ex.getMessage());});
            }
        },"ready-preview").start();
    }
    private String playbackTime(int ms){
        int s=Math.max(0,ms/1000);
        return String.format(Locale.US,"%02d:%02d",s/60,s%60);
    }
    private void playReadyPreview(File file,int from,int to){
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
            final AlertDialog dialog=new AlertDialog.Builder(this).setTitle(readyLabel(from,to)).setView(panel).setPositiveButton("Close",null).create();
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
    private void exportMenu(){if(recording||busy)return;if(countDone()!=segments.length()){toast("Accept every passage first");return;}String[] options={"Clean WAV narration","Production ZIP (WAV + script + timing + raw takes)"};new AlertDialog.Builder(this).setTitle("Export completed story").setItems(options,(d,w)->{
        Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType(w==0?"audio/wav":"application/zip");String title=data.optString("title").replaceAll("[^a-zA-Z0-9 _-]","_");i.putExtra(Intent.EXTRA_TITLE,title+(w==0?".wav":"_production.zip"));startActivityForResult(i,w==0?EXPORT_WAV:EXPORT_ZIP);
    }).show();}
    @Override protected void onActivityResult(int req,int result,Intent i){super.onActivityResult(req,result,i);if(result!=RESULT_OK||i==null||i.getData()==null)return;
        Uri u=i.getData();if(req==IMPORT){try(InputStream in=getContentResolver().openInputStream(u)){if(in==null)throw new IOException("Unable to open document");scriptInput.setText(new String(readBytes(in,1000000),StandardCharsets.UTF_8));if(titleInput.getText().length()==0)titleInput.setText("Imported story");}catch(Exception ex){toast("Import failed: "+ex.getMessage());}}
        else if(req==EXPORT_READY){final int from=readyFrom,to=readyTo;new AlertDialog.Builder(this).setTitle("Export ready passages").setMessage("Clean mode matches the combined preview. Natural mode keeps the full accepted takes. Unfinished passages are excluded.").setPositiveButton("Clean",(d,w)->exportReady(u,from,to,true)).setNeutralButton("Natural",(d,w)->exportReady(u,from,to,false)).setNegativeButton("Cancel",null).show();}
        else if(req==EXPORT_WAV||req==EXPORT_ZIP){new AlertDialog.Builder(this).setTitle("Audio finishing").setMessage("Clean mode trims quiet edges, gently balances volume and adds short gaps. Natural mode preserves the full takes. Internal dramatic pauses are not cut.").setPositiveButton("Clean",(d,w)->export(u,req==EXPORT_ZIP,true)).setNeutralButton("Natural",(d,w)->export(u,req==EXPORT_ZIP,false)).setNegativeButton("Cancel",null).show();}
    }
    private void export(Uri uri,boolean zip,boolean clean){
        if(busy||recording)return;busy=true;refresh();final File dir=project;final JSONArray list=segments;final String script=data.optString("script");
        new Thread(()->{
            try{
                ArrayList<WavEngine.Part> parts=new ArrayList<>();for(int i=0;i<list.length();i++){JSONObject j=list.getJSONObject(i);File f=new File(dir,j.optString("accepted"));if(!f.isFile())throw new IOException("Missing accepted audio for passage "+(i+1));parts.add(WavEngine.analyze(f,clean,clean));}
                try(OutputStream raw=getContentResolver().openOutputStream(uri,"w")){
                    if(raw==null)throw new IOException("Could not open destination");
                    if(!zip)WavEngine.assemble(parts,raw);
                    else try(ZipOutputStream z=new ZipOutputStream(new BufferedOutputStream(raw))){
                        z.putNextEntry(new ZipEntry("narration.wav"));WavEngine.assemble(parts,z);z.closeEntry();
                        entry(z,"script.txt",script);StringBuilder csv=new StringBuilder("passage,start_seconds,end_seconds,script\n"),srt=new StringBuilder();long cursor=0;
                        for(int p=0;p<parts.size();p++){long end=cursor+parts.get(p).length();String text=list.getJSONObject(p).optString("text");
                            csv.append(p+1).append(',').append(WavEngine.seconds(cursor)).append(',').append(WavEngine.seconds(end)).append(",\"").append(text.replace("\"","\"\"")).append("\"\n");
                            srt.append(p+1).append('\n').append(WavEngine.timestamp(cursor)).append(" --> ").append(WavEngine.timestamp(end)).append('\n').append(text).append("\n\n");cursor=end+WavEngine.GAP;}
                        entry(z,"passage_timestamps.csv",csv.toString());entry(z,"passage_timing_draft.srt",srt.toString());entry(z,"README.txt","Narration is original microphone audio. Timing is aligned to accepted passages, not individual words. Draft SRT needs subtitle review. Raw takes are unprocessed WAV files. No recording has been uploaded by this app.\n");
                        File[] originals=dir.listFiles((d,n)->n.endsWith(".wav"));if(originals!=null)for(File f:originals){z.putNextEntry(new ZipEntry("raw_takes/"+f.getName()));try(InputStream in=new BufferedInputStream(new FileInputStream(f))){byte[] buf=new byte[65536];int n;while((n=in.read(buf))!=-1)z.write(buf,0,n);}z.closeEntry();}
                    }
                }
                ui.post(()->{busy=false;refresh();toast("Export saved successfully");});
            }catch(Exception ex){ui.post(()->{busy=false;refresh();toast("Export failed: "+ex.getMessage());});}
        },"story-export").start();
    }
    private void entry(ZipOutputStream z,String name,String text)throws IOException{z.putNextEntry(new ZipEntry(name));z.write(text.getBytes(StandardCharsets.UTF_8));z.closeEntry();}
    private void toast(String s){Toast.makeText(this,s,Toast.LENGTH_LONG).show();}
    @Override protected void onStart(){super.onStart();foreground=true;}
    @Override protected void onStop(){foreground=false;if(recording)stopRecording();if(previewDialog!=null)previewDialog.dismiss();releasePlayer();super.onStop();}
    @Override public void onBackPressed(){if(recording||busy){toast("Stop or finish processing first");return;}if(recordScreen){safeSave();showLibrary();}else if(titleInput!=null&&scriptInput!=null&&project==null){titleInput=null;scriptInput=null;showLibrary();}else super.onBackPressed();}
}
