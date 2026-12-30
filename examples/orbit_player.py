"""Orbit Player: install this trusted file via Admin → Store → Install .py.

Requires only Django / Orbit API 1. Local media stays in the browser; the
playlist must be selected again after closing/reloading the app. Only volume,
speed, shuffle and repeat preferences are saved in the user's Orbit state.
"""

import json

from django.http import JsonResponse
from django.utils.html import json_script

APP = {
    "api_version": 1,
    "slug": "py-orbit-player",
    "name": "Orbit Плеер",
    "description": "Музыка и видео с компьютера: плейлист, перемотка, громкость, скорость и повтор. Без загрузки медиа на сервер.",
    "version": "1.0",
    "category": "Мультимедиа",
    "changelog": "Локальное аудио и видео, drag-and-drop, плейлист, перемешивание, повтор и личные настройки.",
}


def view(request, app):
    if request.method == "POST":
        try:
            if len(request.body) > 4096:
                raise ValueError
            data = json.loads(request.body)
            if not isinstance(data, dict):
                raise ValueError
            volume = data.get("volume")
            speed = data.get("speed")
            if type(volume) not in (int, float) or not 0 <= volume <= 1:
                raise ValueError
            if type(speed) not in (int, float) or speed not in (
                0.5,
                0.75,
                1,
                1.25,
                1.5,
                2,
            ):
                raise ValueError
            if type(data.get("shuffle")) is not bool:
                raise ValueError
            if data.get("repeat") not in ("off", "all", "one"):
                raise ValueError
        except (ValueError, TypeError, UnicodeError):
            return JsonResponse({"error": "Некорректные настройки плеера."}, status=400)
        app.save(
            {
                "volume": volume,
                "speed": speed,
                "shuffle": data["shuffle"],
                "repeat": data["repeat"],
            }
        )
        return JsonResponse({"saved": True})
    saved = app.load()
    if not isinstance(saved, dict):
        saved = {}
    bootstrap = str(json_script(saved, "player-config"))
    body = PLAYER_HTML.replace("__ORBIT_BOOTSTRAP__", bootstrap).replace(
        "__ORBIT_CSRF__", str(app.csrf_input())
    )
    return app.page(APP["name"], body)


PLAYER_HTML = r"""
<style>
main{max-width:1100px;padding:22px}.op{--panel:#f7f5fa;--edge:#ded5e8;--muted:#756881;--ink:#302b3e;--accent:#8259ae;color:var(--ink)}
body[data-theme=dark] .op{--panel:#302739;--edge:#574565;--muted:#c0afce;--ink:#eee6f5;--accent:#ba94e4}
.op *{box-sizing:border-box}.op h1{margin:0;font-size:26px}.op p{margin:5px 0;color:var(--muted)}.op-top,.op-tools,.op-transport,.op-time{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.op-top{justify-content:space-between;margin-bottom:20px}.op-tag{font-size:11px;letter-spacing:2px;color:var(--muted)}
.op button,.op select{border-radius:7px;padding:9px 13px}.op button.secondary{background:var(--panel);color:var(--ink);border:1px solid var(--edge)}.op button:disabled{opacity:.45;cursor:default}.op button[aria-pressed=true]{background:var(--accent);color:#fff}.op button:focus-visible,.op input:focus-visible,.op select:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
.op-grid{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(220px,1fr);gap:18px}.op-card{border:1px solid var(--edge);border-radius:12px;overflow:hidden;background:var(--panel);min-width:0}.op-stage{position:relative;background:#18131f;min-height:250px;display:grid;place-items:center;overflow:hidden}.op video{display:block;width:100%;max-height:380px;background:#18131f}.op video[hidden]{display:none}.op-cover{text-align:center;padding:35px 20px;color:#e6d4f6}.op-cover strong{display:block;font-size:65px;font-weight:300;line-height:1.2}.op-cover p{color:#c0a9d2;max-width:340px}.op-details{padding:16px}.op-track{font-size:18px;font-weight:600;overflow-wrap:anywhere;min-height:29px}.op-sub{font-size:12px;min-height:20px}.op-time{flex-wrap:nowrap;margin:15px 0;font-variant-numeric:tabular-nums;font-size:12px}.op-time span{min-width:38px}.op input[type=range]{accent-color:var(--accent);padding:0;min-width:0;border:0;height:24px;background:transparent}.op-time input{flex:1;width:100%}.op-transport{justify-content:center}.op-transport #op-play{min-width:125px;background:#8259ae}.op-settings{display:flex;gap:16px;flex-wrap:wrap;align-items:center;margin-top:18px;border-top:1px solid var(--edge);padding-top:15px}.op-settings label{display:flex;gap:8px;align-items:center;font-size:12px}.op-settings input{width:105px}.op select{background:var(--panel);color:var(--ink);border:1px solid var(--edge);padding:5px}.op-tools{margin-top:15px}.op-tools button{font-size:12px}.op-status{font-size:12px;min-height:24px;margin-top:10px;color:var(--muted);overflow-wrap:anywhere}
.op-list-head{display:flex;justify-content:space-between;gap:8px;align-items:center;padding:14px;border-bottom:1px solid var(--edge)}.op-list-head h2{font-size:15px;margin:0}.op-list-head span{color:var(--muted);font-size:12px}.op-list{list-style:none;padding:6px;margin:0;max-height:515px;overflow:auto}.op-list li{display:flex;gap:4px;align-items:center;margin:3px 0}.op-list .op-item{display:flex;gap:10px;align-items:center;background:transparent;color:var(--ink);text-align:left;flex:1;min-width:0;padding:10px}.op-item .op-num{color:var(--muted);font-size:12px;min-width:20px}.op-item .op-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.op-list .active{background:var(--edge);border-radius:8px}.op-list .op-remove{background:transparent;color:var(--muted);padding:7px 10px}.op-empty{padding:30px 18px;text-align:center;color:var(--muted)}.op-drop{border:1px dashed var(--edge);border-radius:10px;text-align:center;padding:14px;margin-top:18px;color:var(--muted);font-size:12px}.op-drop.dragging{outline:2px solid var(--accent);background:var(--panel)}.op-note{font-size:12px;margin-top:14px!important}.op [hidden]{display:none!important}
@media(max-width:700px){main{padding:14px}.op-grid{grid-template-columns:minmax(0,1fr)}.op-stage{min-height:190px}.op-list{max-height:240px}.op-top{gap:14px}.op h1{font-size:23px}.op-settings{gap:12px}.op-transport{gap:6px}.op-transport button{padding:9px 11px}.op-tools{gap:6px}}
</style>
<section class="op" aria-label="Медиаплеер">
<div class="op-top"><div><div class="op-tag">ORBIT · LOCAL MEDIA</div><h1>Музыка и кино. В вашей орбите.</h1><p>Выберите файлы — остальное подождёт.</p></div><button type="button" id="op-add">+ Добавить файлы</button></div>
<input type="file" id="op-files" accept="audio/*,video/*,.mp3,.wav,.ogg,.opus,.m4a,.aac,.flac,.mp4,.webm,.ogv,.mov,.mkv" multiple hidden>
<div class="op-grid"><div class="op-card"><div class="op-stage"><video id="op-media" playsinline preload="metadata" hidden></video><div class="op-cover" id="op-cover"><strong aria-hidden="true">♫</strong><p id="op-cover-text">Ваш личный саундтрек.<br>Добавьте музыку или видео.</p></div></div><div class="op-details"><div class="op-track" id="op-title">Ничего не выбрано</div><p class="op-sub" id="op-subtitle">Файлы остаются на вашем устройстве</p>
<div class="op-time"><span id="op-elapsed">0:00</span><input type="range" id="op-seek" min="0" max="1000" value="0" aria-label="Позиция воспроизведения" disabled><span id="op-duration">0:00</span></div>
<div class="op-transport"><button type="button" class="secondary" id="op-prev" aria-label="Предыдущий трек" disabled>←</button><button type="button" id="op-play" disabled>▶ Играть</button><button type="button" class="secondary" id="op-next" aria-label="Следующий трек" disabled>→</button><button type="button" class="secondary" id="op-full" disabled>На весь экран</button></div>
<div class="op-settings"><label>Громкость <input type="range" id="op-volume" min="0" max="100" value="80" aria-label="Громкость"></label><button type="button" class="secondary" id="op-mute" aria-label="Выключить звук" aria-pressed="false">Звук</button><label>Скорость <select id="op-speed"><option value="0.5">0.5×</option><option value="0.75">0.75×</option><option value="1" selected>1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option><option value="2">2×</option></select></label></div>
<div class="op-tools"><button type="button" class="secondary" id="op-shuffle" aria-pressed="false">Перемешать</button><button type="button" class="secondary" id="op-repeat" aria-label="Режим повтора">Повтор: выкл.</button><button type="button" class="secondary" id="op-save">Сохранить настройки</button></div><div class="op-status" id="op-status" role="status" aria-live="polite">Готов к воспроизведению</div>
</div></div><aside class="op-card" aria-label="Плейлист"><div class="op-list-head"><h2>Плейлист <span id="op-count">0 / 200</span></h2><button type="button" class="secondary" id="op-clear" disabled>Очистить</button></div><div class="op-empty" id="op-empty">Пока тихо.<br>Добавьте файлы или перетащите их сюда.</div><ol class="op-list" id="op-list"></ol></aside></div>
<div class="op-drop" id="op-drop">Перетащите аудио или видео в это окно · До 200 файлов в плейлисте</div><p class="op-note">Без загрузки на сервер. После закрытия или перезагрузки окна файлы нужно выбрать заново. Сохраняются только настройки плеера. Поддержка форматов зависит от браузера и кодеков. Клавиши: пробел — пауза, ← / → — 5 секунд (когда фокус не на кнопке или поле).</p>
<div hidden id="op-csrf">__ORBIT_CSRF__</div>__ORBIT_BOOTSTRAP__
</section>
<script>
(()=>{'use strict';
const $=id=>document.getElementById('op-'+id), media=$('media');
let config={};try{config=JSON.parse(document.getElementById('player-config').textContent)||{};}catch(_){}
let queue=[],current=-1,shuffle=config.shuffle===true,repeat=['off','all','one'].includes(config.repeat)?config.repeat:'off',generation=0;
media.volume=typeof config.volume==='number'&&Number.isFinite(config.volume)&&config.volume>=0&&config.volume<=1?config.volume:0.8;
media.playbackRate=[0.5,0.75,1,1.25,1.5,2].includes(config.speed)?config.speed:1;
$('volume').value=Math.round(media.volume*100);$('speed').value=String(media.playbackRate);
const status=text=>{$('status').textContent=text;};
const time=value=>{if(!Number.isFinite(value)||value<0)return '0:00';const n=Math.floor(value),h=Math.floor(n/3600),m=Math.floor(n%3600/60),s=String(n%60).padStart(2,'0');return h?`${h}:${String(m).padStart(2,'0')}:${s}`:`${m}:${s}`;};
function modes(){$('shuffle').setAttribute('aria-pressed',String(shuffle));$('repeat').textContent='Повтор: '+({off:'выкл.',all:'всё',one:'один'}[repeat]);}
function progress(){const d=media.duration,t=media.currentTime;$('elapsed').textContent=time(t);$('duration').textContent=time(d);$('seek').disabled=!Number.isFinite(d)||d<=0;$('seek').value=Number.isFinite(d)&&d>0?Math.round(t/d*1000):0;}
function transport(){$('play').textContent=media.paused?'▶ Играть':'Ⅱ Пауза';$('play').setAttribute('aria-label',media.paused?'Играть':'Пауза');}
function render(){
 $('count').textContent=queue.length+' / 200';$('empty').hidden=queue.length>0;$('clear').disabled=!queue.length;
 for(const id of ['prev','play','next'])$(id).disabled=current<0;
 $('full').disabled=current<0||!queue[current].video||!media.requestFullscreen;
 const fragment=document.createDocumentFragment();
 queue.forEach((item,index)=>{const li=document.createElement('li'),play=document.createElement('button'),num=document.createElement('span'),name=document.createElement('span'),remove=document.createElement('button');
 li.className=index===current?'active':'';play.type='button';play.className='op-item';play.setAttribute('aria-label','Играть: '+item.file.name);if(index===current)play.setAttribute('aria-current','true');num.className='op-num';num.textContent=String(index+1).padStart(2,'0');name.className='op-name';name.textContent=item.file.name;play.title=item.file.name;play.append(num,name);play.addEventListener('click',()=>select(index,true));remove.type='button';remove.className='op-remove';remove.textContent='×';remove.setAttribute('aria-label','Убрать: '+item.file.name);remove.addEventListener('click',()=>removeAt(index));li.append(play,remove);fragment.append(li);});
 $('list').replaceChildren(fragment);
}
function reset(){generation++;media.pause();media.removeAttribute('src');media.load();current=-1;media.hidden=true;$('cover').hidden=false;$('cover-text').textContent='Добавьте музыку или видео.';$('title').textContent='Ничего не выбрано';$('subtitle').textContent='Файлы остаются на вашем устройстве';progress();transport();}
async function play(){const ticket=generation;try{await media.play();if(ticket===generation)status('Воспроизведение');}catch(error){if(ticket!==generation||error.name==='AbortError')return;status(error.name==='NotAllowedError'?'Нажмите «Играть», чтобы разрешить воспроизведение.':'Не удалось воспроизвести файл. Проверьте формат и кодек.');}transport();}
function select(index,autoplay){if(!queue[index])return;generation++;media.pause();current=index;const item=queue[index];media.src=item.url;media.hidden=!item.video;$('cover').hidden=item.video;$('cover-text').textContent='Аудио · Orbit Player';$('title').textContent=item.file.name;$('subtitle').textContent=(item.video?'Видео':'Аудио')+' · '+(item.file.size/1024/1024).toFixed(1)+' МБ · локальный файл';media.load();media.playbackRate=Number($('speed').value);progress();render();status('Файл выбран');if(autoplay)play();}
function advance(direction,automatic=false){if(!queue.length)return;if(automatic&&repeat==='one'){media.currentTime=0;play();return;}let next=current+direction;if(shuffle&&queue.length>1){next=Math.floor(Math.random()*(queue.length-1));if(next>=current)next++;}else if(next<0||next>=queue.length){if(automatic&&repeat==='off'){status('Плейлист завершён');transport();return;}next=(next+queue.length)%queue.length;}select(next,true);}
function removeAt(index){const was=current===index,playing=!media.paused,item=queue[index];if(was){generation++;media.pause();media.removeAttribute('src');media.load();}queue.splice(index,1);URL.revokeObjectURL(item.url);if(!queue.length){reset();status('Плейлист пуст');}else if(was)select(Math.min(index,queue.length-1),playing);else if(index<current)current--;render();}
function add(files){let added=0,skipped=0;for(const file of files){if(queue.length>=200){skipped++;continue;}const ext=(file.name.split('.').pop()||'').toLowerCase(),isVideo=file.type.startsWith('video/')||['mp4','webm','ogv','mov','mkv'].includes(ext),supported=isVideo||file.type.startsWith('audio/')||['mp3','wav','ogg','opus','m4a','aac','flac'].includes(ext);if(!supported){skipped++;continue;}queue.push({file,url:URL.createObjectURL(file),video:isVideo});added++;}if(current<0&&queue.length)select(0,false);render();status(`Добавлено: ${added}.`+(skipped?` Пропущено: ${skipped} (формат или лимит).`:''));}
$('add').onclick=()=>$('files').click();$('files').onchange=event=>{add(event.target.files);event.target.value='';};
$('play').onclick=()=>{if(current<0)return;if(media.paused)play();else media.pause();};$('prev').onclick=()=>{if(media.currentTime>3){media.currentTime=0;return;}advance(-1);};$('next').onclick=()=>advance(1);
$('seek').oninput=()=>{if(Number.isFinite(media.duration)&&media.duration>0)media.currentTime=Number($('seek').value)/1000*media.duration;};
$('volume').oninput=()=>{media.volume=Number($('volume').value)/100;if(media.volume>0)media.muted=false;};$('mute').onclick=()=>{media.muted=!media.muted;};
media.addEventListener('volumechange',()=>{$('mute').textContent=media.muted?'Без звука':'Звук';$('mute').setAttribute('aria-pressed',String(media.muted));$('mute').setAttribute('aria-label',media.muted?'Включить звук':'Выключить звук');});
$('speed').onchange=()=>{media.playbackRate=Number($('speed').value);};$('shuffle').onclick=()=>{shuffle=!shuffle;modes();};$('repeat').onclick=()=>{repeat={off:'all',all:'one',one:'off'}[repeat];modes();};
$('clear').onclick=()=>{reset();for(const item of queue)URL.revokeObjectURL(item.url);queue=[];render();status('Плейлист очищен');};
$('full').onclick=async()=>{try{await media.requestFullscreen();}catch(_){status('Полноэкранный режим недоступен в этом окне. Откройте приложение отдельной вкладкой.');}};
$('save').onclick=async()=>{const button=$('save');button.disabled=true;try{const response=await fetch(location.href,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRFToken':$('csrf').querySelector('input').value},body:JSON.stringify({volume:media.volume,speed:Number($('speed').value),shuffle,repeat})});if(!response.ok||!response.headers.get('content-type')?.includes('application/json'))throw new Error();const result=await response.json();if(result.saved!==true)throw new Error();status('Настройки сохранены в вашей учётной записи.');}catch(_){status('Не удалось сохранить настройки. Проверьте соединение и вход в Orbit, затем повторите.');}finally{button.disabled=false;}};
for(const event of ['timeupdate','loadedmetadata','durationchange','emptied'])media.addEventListener(event,progress);
for(const event of ['play','pause','ended'])media.addEventListener(event,transport);
media.addEventListener('pause',()=>{if(current>=0&&!media.ended)status('Пауза');});media.addEventListener('ended',()=>advance(1,true));media.addEventListener('error',()=>{if(current>=0)status('Браузер не смог открыть файл: неподдерживаемый кодек, повреждённый или недоступный файл. Попробуйте MP3, MP4 (H.264/AAC) или WebM.');});
for(const event of ['dragenter','dragover'])document.addEventListener(event,e=>{if(Array.from(e.dataTransfer?.types||[]).includes('Files')){e.preventDefault();$('drop').classList.add('dragging');}});
document.addEventListener('dragleave',e=>{if(!e.relatedTarget)$('drop').classList.remove('dragging');});document.addEventListener('drop',e=>{e.preventDefault();$('drop').classList.remove('dragging');if(e.dataTransfer?.files.length)add(e.dataTransfer.files);});
document.addEventListener('keydown',e=>{if(e.altKey||e.ctrlKey||e.metaKey||e.target.closest('input,select,textarea,button,a,[contenteditable]')||current<0)return;if(e.code==='Space'){e.preventDefault();$('play').click();}if(['ArrowLeft','ArrowRight'].includes(e.code)&&Number.isFinite(media.duration)){e.preventDefault();media.currentTime=Math.min(media.duration,Math.max(0,media.currentTime+(e.code==='ArrowRight'?5:-5)));}});
window.addEventListener('pagehide',event=>{media.pause();if(!event.persisted)for(const item of queue)URL.revokeObjectURL(item.url);});
modes();render();
})();
</script>
"""
