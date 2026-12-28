// ============================================================
// app.js — Gestión automatizada QA
// ============================================================
{
    const $=id=>document.getElementById(id);
    const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const toast=m=>{const t=$('toast');t.textContent=m;t.classList.add('on');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('on'),3200)};
    const SIN='Sin asignar';
    let siguiendo=false,CFG={},P=null,CASOS=[],SEL=new Set(),archivo=null,poll=null,expoll=null,ultimoTrabajo=null,ejecutando=false,ADIC=[],anxEstado=null,DOC=null,NV={dft:null,anx:[],quitar:new Set()};

    async function api(url,opt={}){
        const r=await fetch(url,opt);
        if(!r.ok){let m=r.statusText;try{const j=await r.json();m=j.detail||m}catch{}throw new Error(typeof m==='string'?m:JSON.stringify(m))}
        return r.status===204?null:(r.headers.get('content-type')||'').includes('json')?r.json():r;
    }
    const post=(url,body)=>api(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const yo=()=>$('yo').value;
    const necesitaYo=()=>{if(!yo()){toast('Primero elige tu nombre de analista (arriba a la derecha)');$('yo').focus();return true}return false};

    // ---------------------------------------------------------------- motor de análisis
    function motorElegido(){ return document.querySelector('input[name="motor"]:checked')?.value || 'api'; }
    function actualizarMotorTxt(){
        const m = motorElegido(), listo = window.__IA_LISTA__, t = $('motorTxt');
        $('go').textContent = m === 'manual' ? 'Preparar paquete de análisis' : 'Generar testsuite';
        if (!t) return;
        if (m === 'manual') { t.textContent = 'La app prepara un paquete para que lo analices con la IA que prefieras.'; return; }
        if (m === 'api' && !listo) t.textContent = '⚠️ No hay API Key válida. Configúrala en el paso 5 o cambia a Claude Code.';
        else if (m === 'api') t.textContent = 'Se usará la API Key guardada. Si falla, el proyecto queda en esperando_manual.';
        else t.textContent = 'Se usará el comando de Claude Code en tu máquina.';
    }
    document.querySelectorAll('input[name="motor"]').forEach(r => r.addEventListener('change', actualizarMotorTxt));
    document.addEventListener('ia:estado', () => actualizarMotorTxt());

    // ---------------------------------------------------------------- inicio
    async function init(){
        CFG=await api('/api/config');
        pintarCreds();
        for(const a of CFG.analistas){$('yo').add(new Option(a,a));}
        $('yo').value=localStorage.getItem('qa_yo')||'';
        $('yo').onchange=()=>{localStorage.setItem('qa_yo',yo());cmdRunner();if(P&&!ejecutando)retomarEjecucion(P.slug)};
        const an=$('fAn'),asg=$('asgSel');
        an.add(new Option(SIN,''));CFG.analistas.forEach(a=>{an.add(new Option(a,a));asg.add(new Option(a,a))});asg.add(new Option(SIN,''));
        $('afd').value=CFG.hoy;
        const info=$('iaInfo');info.hidden=false;
        info.innerHTML=`<span>El análisis del DFT usa el <b>motor seleccionado</b> en el paso 1. Configura la API Key en el paso 5 o usa Claude Code local.</span>`;
        await cargarProyectos(localStorage.getItem('qa_proy')||'');
        cmdRunner();
        actualizarMotorTxt();
    }
    function cmdRunner(){$('mdlCmd').textContent=`python -m runner.runner_local --servidor ${location.origin} --analista ${yo()||'TuNombre'}`}

    const rutaTestsuite=slug=>`/api/proyectos/${encodeURIComponent(slug)}/descargar/testsuite`;
    function urlTestsuite(){
        return P?.testsuite && P.slug===$('proy').value ? rutaTestsuite(P.slug) : '';
    }
    function actualizarDescargaTestsuite(){
        $('dlXls').disabled=!urlTestsuite();
    }
    function descargarTestsuite(){const url=urlTestsuite();if(url)location.href=url}

    document.querySelectorAll('.card .plg').forEach(boton=>{
        boton.onclick=()=>{
            const plegada=boton.closest('.card').classList.toggle('plegada');
            boton.setAttribute('aria-expanded',String(!plegada));
            boton.textContent=plegada?'Desplegar ▼':'Contraer ▲';
        };
    });

    async function cargarProyectos(sel){
        const ps=await api('/api/proyectos');const s=$('proy');
        s.innerHTML='<option value="">+ Nuevo proyecto</option>'+ps.map(p=>`<option value="${esc(p.slug)}">${esc(p.nombre)}${p.codigo?' · '+esc(p.codigo):''}</option>`).join('');
        s.value=ps.some(p=>p.slug===sel)?sel:'';
        s.onchange=()=>abrir(s.value);
        await abrir(s.value);
    }

    // Quita de la pantalla los datos del proyecto anterior en las secciones 3, 4 y 5 (no toca lo guardado).
    function vaciarSecciones(){
        ['tsName','odCnt','ocCnt','openTxt','aprOk','genTxt','dedTxt','cnt','exTit','exEst'].forEach(id=>$(id).textContent='');
        ['kpi','prev','odTb','ocTb','autres','dedLst','tb','exRes','exLog','exLinks'].forEach(id=>$(id).innerHTML='');
        ['openWrap','autres','ded','lst','sug','exCtl'].forEach(id=>$(id).hidden=true);
        $('dlMd').hidden=false;$('aprOk').style.display='none';$('afn').value='';$('openOk').checked=false;$('exBar').style.width='0';
        $('gen').textContent='Generar automatización';$('runSel').disabled=$('runFail').disabled=true;
        anxEstado=null;DOC=null;cerrarVersion();mostrarDocumentos(false);
        $('cam').hidden=true;$('prevBox').hidden=false;['camTb','camSinTb','camKpi','nvTb'].forEach(id=>$(id).innerHTML='');
        $('c3Tit').textContent='Testsuite generada';$('c3Sub').textContent='Revisa el resumen y descarga el Excel';
        OBS=[];DED={datos:[],consultas:[]};ABIERTOS.clear();
    }

    // Deja la página lista para un proyecto nuevo. No borra proyectos ni credenciales guardadas.
    $('limpiar').onclick=async()=>{
        const seguia=ejecutando;
        $('proy').value='';
        await abrir('');
        ['fi','impFi','jsonFi','revFi','anxFi','nvFi','nvAnxFi'].forEach(id=>$(id).value='');
        $('c1err').textContent='';$('fname').textContent='';$('fsize').textContent='';
        $('optDemo').checked=false;$('optVideo').checked=false;
        $('c1').scrollIntoView({behavior:'smooth',block:'start'});$('pNom').focus({preventScroll:true});
        toast(seguia?'Listo para un proyecto nuevo. La ejecución anterior sigue: vuelve a elegir su proyecto para controlarla':'Listo para un proyecto nuevo');
    };

    const ORDEN=['nuevo','procesando','esperando_manual','error','generado','aprobado','automatizado'];
    async function abrir(slug){
        localStorage.setItem('qa_proy',slug);clearInterval(poll);siguiendo=false;
        clearInterval(expoll);ultimoTrabajo=null;ejecutando=false;$('exec').hidden=true;
        ['c2','c3','c4','c5'].forEach(c=>$(c).classList.add('off'));
        P=null;CASOS=[];SEL.clear();vaciarSecciones();
        actualizarDescargaTestsuite();
        if(!slug){$('c1').classList.remove('off');$('pNom').value='';archivo=null;ADIC=[];pintarAdicionales();$('fbox').hidden=true;$('go').disabled=true;$('log').innerHTML='';$('pbar').style.width='0';$('pct').textContent='0%';$('stTxt').textContent='Esperando archivo';$('manual').hidden=true;ICONOS.forEach((_,i)=>$('st'+i).className='st');$('exec').hidden=true;
            $('fAn').value='*';['fRf','fQ','fAu','fEs'].forEach(id=>$(id).value='');filtros();return}
        const proyecto=await api(`/api/proyectos/${slug}`);
        if($('proy').value!==slug)return;
        P=proyecto;
        actualizarDescargaTestsuite();
        $('c1').classList.remove('off');$('pNom').value=P.nombre;
        const e=P.etapa;
        await cargarDocumentos();
        if(P?.slug!==slug)return;
        if(['procesando','esperando_manual','error'].includes(e)||P.ia_modo!=='importado'){$('c2').classList.remove('off');await progreso()}
        if(P?.slug!==slug)return;
        if(['procesando'].includes(e)){siguiendo=true;poll=setInterval(progreso,1500)}
        if(ORDEN.indexOf(e)>=ORDEN.indexOf('generado'))await mostrarTestsuite();
        if(P?.slug===slug)await retomarEjecucion(slug);
    }

    // ---------------------------------------------------------------- 1. carga
    function zonaCarga(id,input,alElegir){
        const z=$(id),inp=$(input);
        ['dragenter','dragover'].forEach(ev=>z.addEventListener(ev,e=>{e.preventDefault();z.classList.add('over')}));
        ['dragleave','drop'].forEach(ev=>z.addEventListener(ev,e=>{e.preventDefault();z.classList.remove('over')}));
        z.addEventListener('drop',e=>alElegir([...e.dataTransfer.files]));
        z.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();inp.click()}});
        inp.onchange=()=>{alElegir([...inp.files]);inp.value=''};
    }
    zonaCarga('drop','fi',fs=>elegir(fs[0]));
    const ES_DFT=/\.(docx|pdf|md|txt)$/i;
    function elegir(f){
        if(!f)return;$('c1err').textContent='';
        if(!ES_DFT.test(f.name)){$('c1err').textContent='Formato no soportado: usa .docx, .pdf o .md';return}
        archivo=f;$('fbox').hidden=false;$('fname').textContent=f.name;$('fsize').textContent=(f.size/1024/1024).toFixed(2)+' MB';
        if(!$('pNom').value)$('pNom').value=f.name.replace(/\.[^.]+$/,'');
        $('go').disabled=false;
    }
    // Documentos adicionales: sin límite de cantidad; se van sumando en cada selección
    const MAX_ANEXO=50*1024*1024;
    const peso=n=>n<1024*1024?Math.max(1,Math.round(n/1024))+' KB':(n/1024/1024).toFixed(2)+' MB';
    function filtrarAnexos(fs){
        const malos=fs.filter(f=>!f.size||f.size>MAX_ANEXO);
        if(malos.length)toast(`No se agregó ${malos.map(f=>f.name).join(', ')}: ${malos.some(f=>f.size)?'supera 50 MB':'está vacío'}`);
        return fs.filter(f=>!malos.includes(f));
    }
    const mismo=(a,b)=>a.name===b.name&&a.size===b.size&&a.lastModified===b.lastModified;
    function sumar(lista,fs){for(const f of filtrarAnexos(fs))if(!lista.some(x=>mismo(x,f)))lista.push(f)}
    function elegirAdicionales(fs){sumar(ADIC,fs);pintarAdicionales()}
    function pintarAdicionales(){
        $('anxSel').innerHTML=ADIC.map((f,i)=>`<div class="file"><b>${esc(f.name)}</b><span>${peso(f.size)}</span><button type="button" class="lnk" data-i="${i}" aria-label="Quitar ${esc(f.name)}">Quitar</button></div>`).join('');
        $('anxSel').querySelectorAll('button').forEach(b=>b.onclick=()=>{ADIC.splice(+b.dataset.i,1);pintarAdicionales()});
    }
    zonaCarga('dropAnx','anxFi',elegirAdicionales);

    // Documentación de un proyecto ya creado y nuevas versiones
    function mostrarDocumentos(si){$('c1Doc').hidden=!si;$('c1Nuevo').hidden=si;if(!si){$('c1Tit').textContent='Cargar el DFT';$('c1Sub').textContent='.docx, .pdf o .md · máximo 50 MB'}}
    function cerrarVersion(){NV={dft:null,anx:[],quitar:new Set()};$('nvPanel').hidden=true;$('nvBtn').setAttribute('aria-expanded','false');$('nvErr').textContent='';if(DOC)pintarDocumentos()}
    const plural=(n,uno,varios)=>`${n} ${n===1?uno:varios}`;
    function pintarDocumentos(){
        const d=DOC,corrige=d.modo==='corregir',prep=d.comparando?d.version+1:d.version,abierto=!$('nvPanel').hidden;
        mostrarDocumentos(true);
        $('c1Tit').textContent='Documentación del proyecto';
        $('c1Sub').innerHTML=`Versión actual: <b>v${d.version}</b>${d.dft?` · DFT ${esc(d.dft)}`:' · sin DFT'} · ${plural(d.anexos.length,'archivo complementario','archivos complementarios')}${d.comparando?` · <b>v${prep} en preparación</b>`:''}`;
        $('nvBtn').textContent=(corrige?`Corregir o agregar documentos de la v${prep}`:'Subir nueva versión del DFT')+(abierto?' ▲':' ▼');
        $('nvBtn').disabled=!d.modo;
        $('nvVolver').hidden=!d.puede_cancelar;$('nvVolver').textContent=`Descartar la v${prep} y volver a la v${d.version}`;
        $('nvGo').textContent=corrige?'Guardar documentos y analizar de nuevo':`Crear versión v${d.version+1} y analizar`;
        const v=corrige?prep:d.version+1;
        $('nvInfo').innerHTML=corrige&&!d.comparando?'Se repetirá el análisis con estos documentos. Si no subes otro DFT, se usa el actual.'
            :`<b>La v${v} parte de la testsuite v${v-1} y solo cambia lo nuevo o corregido</b><ol><li>Comparar con la v${v-1}</li><li>Actualizar testsuite</li><li>Revisar cambios</li><li>Aprobar</li><li>Automatizar</li></ol><p class="sub" style="margin-top:10px">Los casos sin cambios conservan su estado, asignación y observaciones. La v${v-1} queda guardada completa. Si no subes un DFT nuevo, se usa el actual.</p>`;
        pintarVersion();
        const url=(n,t)=>`/api/proyectos/${encodeURIComponent(P.slug)}/version/${n}/${t}`;
        const fila=(x,actual)=>`<tr><td data-l="Versión">v${x.n}${actual?' <span class="pill okp">Actual</span>':''}</td><td data-l="DFT">${x.dft?`<a href="${url(x.n,'dft')}">${esc(x.dft)}</a>`:'Sin DFT'}</td><td data-l="Complementarios">${plural(x.anexos,'archivo','archivos')}</td><td data-l="Testsuite">${x.testsuite?`<a href="${url(x.n,'testsuite')}">Descargar Excel</a>`:'Aún no generada'}</td><td data-l="Fecha">${esc(x.fecha)}<br><span class="sub">${esc(x.analista)}</span></td></tr>`;
        const previas=[...d.versiones].reverse().map(x=>fila(x,d.comparando&&x.n===d.version));
        $('nvTb').innerHTML=(d.comparando?'':fila({n:d.version,dft:d.dft,anexos:d.anexos.length,testsuite:d.testsuite,fecha:d.fecha,analista:d.analista},true))+previas.join('');
    }
    const LECTURA={ok:['okp','Leído'],imagen:['pend','Solo referencia'],sin_lectura:['pend','No se lee'],pendiente:['pend','Por leer']};
    function pintarVersion(){
        const quitar=(t,k,n)=>`<button type="button" class="lnk" data-t="${t}" data-k="${esc(k)}" aria-label="Quitar ${esc(n)}">Quitar</button>`;
        $('nvDft').innerHTML=NV.dft?`<div class="file"><b>${esc(NV.dft.name)}</b><span>${peso(NV.dft.size)}</span>${quitar('dft','',NV.dft.name)}</div>`:'';
        const ruta=a=>`/api/proyectos/${encodeURIComponent(P.slug)}/archivo?ruta=${encodeURIComponent('Documento/Anexos/'+a.nombre)}`;
        $('nvAnx').innerHTML=DOC.anexos.filter(a=>!NV.quitar.has(a.id)).map(a=>{const [c,t]=LECTURA[a.lectura]||LECTURA.pendiente;return `<div class="file"><b><a href="${ruta(a)}" download="${esc(a.nombre)}" style="color:inherit">${esc(a.nombre)}</a> <span class="pill ${c}">${t}</span>${a.detalle?`<br><span class="sub" style="font-weight:400">${esc(a.detalle)}</span>`:''}</b><span>${peso(a.tamano)}</span>${quitar('id',a.id,a.nombre)}</div>`}).join('')
            +NV.anx.map((f,i)=>`<div class="file"><b>${esc(f.name)} <span class="pill pend">Nuevo</span></b><span>${peso(f.size)}</span>${quitar('nuevo',i,f.name)}</div>`).join('')
            +(NV.quitar.size?`<p class="sub">${plural(NV.quitar.size,'archivo se quitará','archivos se quitarán')} de esta versión. <button type="button" class="lnk" data-t="deshacer">Deshacer</button></p>`:'');
        $('nvPanel').querySelectorAll('.cargas button').forEach(b=>b.onclick=()=>{
            const {t,k}=b.dataset;
            if(t==='dft')NV.dft=null;else if(t==='id')NV.quitar.add(k);else if(t==='nuevo')NV.anx.splice(+k,1);else NV.quitar.clear();
            pintarVersion();
        });
        $('nvGo').disabled=DOC.modo!=='corregir'&&!NV.dft&&!NV.anx.length&&!NV.quitar.size;
    }
    async function cargarDocumentos(){
        const slug=P.slug,d=await api(`/api/proyectos/${slug}/documentos`);
        if(P?.slug!==slug)return;
        DOC=d;$('nvMotor').value=d.motor;
        if(!d.modo)$('nvPanel').hidden=true;
        pintarDocumentos();
    }
    zonaCarga('nvDrop','nvFi',([f])=>{
        if(!f)return;$('nvErr').textContent='';
        if(!ES_DFT.test(f.name)){$('nvErr').textContent='Formato no soportado: usa .docx, .pdf o .md';return}
        if(filtrarAnexos([f]).length){NV.dft=f;pintarVersion()}
    });
    zonaCarga('nvDropAnx','nvAnxFi',fs=>{sumar(NV.anx,fs);pintarVersion()});
    $('nvBtn').onclick=()=>{const abrir=$('nvPanel').hidden;$('nvPanel').hidden=!abrir;$('nvBtn').setAttribute('aria-expanded',String(abrir));pintarDocumentos()};
    $('nvNo').onclick=cerrarVersion;
    $('nvGo').onclick=async()=>{
        if(necesitaYo())return;
        const motor=$('nvMotor').value,slug=P.slug;
        if(motor==='api'&&!window.__IA_LISTA__){$('nvErr').textContent='No hay API Key de IA válida. Configúrala arriba o elige el análisis manual.';return}
        const fd=new FormData();fd.append('analista',yo());fd.append('motor',motor);
        if(NV.dft)fd.append('archivo',NV.dft);
        NV.anx.forEach(f=>fd.append('adicionales',f));NV.quitar.forEach(id=>fd.append('quitar',id));
        $('nvGo').disabled=true;$('nvErr').textContent='';
        try{await api(`/api/proyectos/${slug}/version`,{method:'POST',body:fd});if(P?.slug===slug)await abrir(slug)}
        catch(e){$('nvErr').textContent=e.message;$('nvGo').disabled=false}
    };
    $('nvVolver').onclick=async()=>{
        if(!confirm(`Se descartan los documentos de la v${DOC.version+1} y el proyecto vuelve a la v${DOC.version}, tal como estaba. ¿Continuar?`))return;
        const slug=P.slug;
        try{await post(`/api/proyectos/${slug}/version/cancelar`,{});if(P?.slug===slug)await abrir(slug);toast('El proyecto volvió a la versión anterior')}catch(e){toast(e.message)}
    };
    $('go').onclick=async()=>{
        if(necesitaYo()||!archivo)return;
        const motor=motorElegido();
        if(motor==='api' && !window.__IA_LISTA__){
            $('c1err').textContent='No hay API Key de IA válida. Configúrala arriba o elige el análisis manual.';
            return;
        }
        const fd=new FormData();
        fd.append('nombre',$('pNom').value||archivo.name);
        fd.append('analista',yo());
        fd.append('motor',motor);
        fd.append('archivo',archivo);
        ADIC.forEach(f=>fd.append('adicionales',f));
        $('go').disabled=true;
        try{const p=await api('/api/proyectos',{method:'POST',body:fd});await cargarProyectos(p.slug)}
        catch(e){$('c1err').textContent=e.message;$('go').disabled=false}
    };
    $('impBtn').onclick=()=>{if(!necesitaYo())$('impFi').click()};
    $('impFi').onchange=async()=>{
        const f=$('impFi').files[0];if(!f)return;
        const fd=new FormData();fd.append('nombre',$('pNom').value||f.name.replace(/\.xlsx$/i,''));fd.append('analista',yo());fd.append('archivo',f);
        try{const p=await api('/api/proyectos/importar',{method:'POST',body:fd});toast('Testsuite importada');await cargarProyectos(p.slug)}
        catch(e){$('c1err').textContent=e.message}
        $('impFi').value='';
    };

    // ---------------------------------------------------------------- 2. proceso
    const ICONOS=[['Documento','DFT','<path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z"/><path d="M14 3v5h5"/>'],
        ['Markdown','.md','<path d="M4 6h16v12H4z"/><path d="M7 15V9l2.5 3L12 9v6m3-2 2 2 2-2m-2 2V9"/>'],
        ['Observaciones','análisis','<circle cx="11" cy="11" r="6"/><path d="m20 20-4.5-4.5M11 8v3m0 3h.01"/>'],
        ['Pairwise','matriz','<path d="M4 4h16v16H4zM4 10h16M4 15h16M10 4v16M15 4v16"/>'],
        ['Testsuite','.xlsx','<path d="M5 4h14v16H5z"/><path d="m9 9 6 6m0-6-6 6"/>']];
    $('belt').innerHTML=ICONOS.map((x,i)=>`<div class="st" id="st${i}"><div class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">${x[2]}</svg></div><b>${x[0]}</b><small>${x[1]}</small></div>`).join('');
    const A_ICONO=[0,0,1,2,3,3,4];
    async function progreso(){
        if(!P)return;
        const slug=P.slug;
        const g=await api(`/api/proyectos/${slug}/progreso`);
        if(P?.slug!==slug)return;
        if(g.estado!==anxEstado){const primera=anxEstado===null;anxEstado=g.estado;if(!primera)cargarDocumentos().catch(()=>{})}
        const n=g.etapas.length,et=g.estado==='ok'?n:Math.max(0,g.etapa);
        const manual=P.motor!=='claude_code',espera=manual?'Esperando el JSON del análisis':'Esperando el análisis de Claude Code';
        const pct=g.estado==='ok'?100:g.estado==='sin_proceso'?(P.etapa==='generado'||ORDEN.indexOf(P.etapa)>3?100:0):Math.round(et/n*100);
        $('pbar').style.width=pct+'%';$('pct').textContent=pct+'%';
        const ic=et>=n?5:A_ICONO[et]??0;
        ICONOS.forEach((_,i)=>{$('st'+i).className='st'+(i<ic?' done':i===ic&&g.estado==='corriendo'?' act':'')});
        $('c2').classList.toggle('run',g.estado==='corriendo');
        $('stTxt').textContent={corriendo:g.etapas[et]||'Procesando',ok:'Proceso terminado',error:'Error: '+(g.error||''),manual:espera,sin_proceso:P.etapa==='esperando_manual'?espera:'Sin proceso activo'}[g.estado]||'';
        const log=$('log');log.innerHTML=g.log.map(l=>`<p>${esc(l).replace(/^(\d\d:\d\d:\d\d)/,'<em>$1</em>')}</p>`).join('');log.scrollTop=log.scrollHeight;
        const esperando=g.estado==='manual'||(g.estado==='sin_proceso'&&P.etapa==='esperando_manual');
        $('manual').hidden=!esperando;$('ccCmd').textContent=`/analizar-dft ${P.slug}`;
        $('manTit').textContent=DOC?.comparando?`Compara la v${DOC.version+1} con la IA que prefieras`:manual?'Analiza el DFT con la IA que prefieras':'Analiza el DFT con Claude Code';
        ['ccTxt','ccFila','manSum'].forEach(i=>$(i).hidden=manual);if(manual)$('manDet').open=true;
        if(esperando){if(!siguiendo){siguiendo=true;clearInterval(poll);poll=setInterval(progreso,3000)}return}
        if(g.estado==='ok'||g.estado==='error'){
            clearInterval(poll);
            if(g.estado==='ok'&&siguiendo){
                const proyecto=await api(`/api/proyectos/${slug}`);
                if(P?.slug!==slug)return;
                P=proyecto;
                await mostrarTestsuite();
                toast('Testsuite generada');
            }
            siguiendo=false;
        }
    }
    $('ccCopy').onclick=()=>navigator.clipboard.writeText($('ccCmd').textContent).then(()=>toast('Comando copiado')).catch(()=>toast('Copia el comando a mano'));
    $('dlPaq').onclick=()=>location.href=`/api/proyectos/${P.slug}/descargar/paquete`;
    $('upJson').onclick=()=>$('jsonFi').click();
    $('jsonFi').onchange=async()=>{
        const f=$('jsonFi').files[0];if(!f)return;const fd=new FormData();fd.append('archivo',f);
        try{P=await api(`/api/proyectos/${P.slug}/manual`,{method:'POST',body:fd});await cargarDocumentos();await progreso();await mostrarTestsuite()}catch(e){toast(e.message)}
        $('jsonFi').value='';
    };

    // ---------------------------------------------------------------- 3. testsuite
    async function mostrarTestsuite(){
        actualizarDescargaTestsuite();
        const slug=P.slug,casos=await api(`/api/proyectos/${slug}/casos`),obs=await api(`/api/proyectos/${slug}/observaciones`);
        if(P?.slug!==slug)return;   // se limpió o se cambió de proyecto mientras cargaba
        CASOS=casos;
        $('c3').classList.remove('off');$('tsName').textContent=P.testsuite;
        const rfs=[...new Set(CASOS.map(c=>c.rf))];
        const cuenta=k=>CASOS.filter(c=>c.criticidad===k).length;
        $('kpi').innerHTML=[['Casos',CASOS.length],['RF',rfs.length],['Obs. DFT',obs.length],['Alta',cuenta('Alta')],['Media',cuenta('Media')],
            ['PASS',CASOS.filter(c=>c.estado==='PASS').length],['FAIL',CASOS.filter(c=>c.estado==='FAIL').length]].map(([k,v])=>`<div><b>${v}</b>${k}</div>`).join('');
        $('prev').innerHTML=rfs.map(rf=>CASOS.find(c=>c.rf===rf)).map(c=>`<tr><td data-l="Caso">${esc(c.caso)}</td><td data-l="RF / CA / RN">${esc(c.referencias)}</td><td data-l="Escenario">${esc(c.escenario)}</td><td data-l="Criticidad"><span class="pill ${c.criticidad==='Alta'?'alta':'media'}">${esc(c.criticidad)}</span></td></tr>`).join('');
        $('dlMd').hidden=!DOC?.dft;
        pintarCambios();
        pintarObservaciones(obs);
        $('c4').classList.remove('off');
        const ap=P.aprobacion;
        $('aprOk').style.display=ap?'block':'none';
        if(ap)$('aprOk').textContent=`Aprobada el ${ap.fecha} por ${ap.analista_funcional} (registró ${ap.registrado_por}). ${ap.nota||''}`;
        if(ORDEN.indexOf(P.etapa)>=ORDEN.indexOf('aprobado')){$('c5').classList.remove('off');await estadoAutomatizacion()}
    }
    // Cambios de la versión actual frente a la anterior
    const TIPO={modificado:['pend','Modificado'],nuevo:['okp','Nuevo'],retirar:['fail','Por retirar']};
    function pintarCambios(){
        const ch=P.cambios,v=P.version;
        $('cam').hidden=!ch;$('prevBox').hidden=!!ch;
        $('c3Tit').textContent=ch?`Testsuite v${v}: cambios frente a la v${v-1}`:'Testsuite generada';
        $('c3Sub').textContent=ch?'Revisa solo lo que cambió antes de aprobar':'Revisa el resumen y descarga el Excel';
        if(!ch)return;
        const n=t=>ch.items.filter(i=>i.tipo===t).length,caso=id=>CASOS.find(c=>c.caso===id);
        const pend=ch.items.filter(i=>i.tipo==='retirar'&&!i.decision).length;
        $('camTit').textContent=pend?`Falta decidir ${plural(pend,'caso','casos')} por retirar`:'Casos con cambios';
        $('camKpi').innerHTML=[[ch.sin_cambios,'Sin cambios'],[n('modificado'),'Modificados'],[n('nuevo'),'Nuevos'],[n('retirar'),'Por retirar']].map(([a,b])=>`<div><b>${a}</b>${b}</div>`).join('');
        $('camTb').innerHTML=ch.items.map(i=>{
            const c=caso(i.caso),[cl,t]=i.decision==='retirar'?['no','Retirado']:i.decision==='mantener'?['si','Se mantiene']:TIPO[i.tipo];
            const accion=i.tipo==='retirar'&&!i.decision?`<div class="row"><button type="button" data-c="${esc(i.caso)}" data-a="retirar">Retirar</button><button type="button" data-c="${esc(i.caso)}" data-a="mantener">Mantener</button></div>`:'';
            const estado=!c?'—':i.tipo==='modificado'&&i.estado_anterior!==c.estado?`${esc(i.estado_anterior)} → ${esc(c.estado)}`:esc(c.estado);
            return `<tr><td data-l="Caso">${esc(i.caso)}</td><td data-l="Escenario">${esc(c?.escenario||i.escenario)}</td><td data-l="Cambio y motivo"><span class="pill ${cl}">${t}</span><br><span class="sub">${esc(i.motivo)}</span>${accion}</td><td data-l="Estado">${estado}</td><td data-l="Asignado">${esc(c?c.asignado||SIN:'—')}</td></tr>`}).join('')
            ||'<tr><td colspan="5">Ningún caso cambió con esta versión.</td></tr>';
        $('camTb').querySelectorAll('button').forEach(b=>b.onclick=async()=>{
            if(necesitaYo())return;
            const slug=P.slug,botones=$('camTb').querySelectorAll('button');botones.forEach(x=>x.disabled=true);
            try{const p=await post(`/api/proyectos/${slug}/version/decidir`,{caso:b.dataset.c,accion:b.dataset.a,analista:yo()});if(P?.slug!==slug)return;P=p;await mostrarTestsuite();
                toast(b.dataset.a==='retirar'?`${b.dataset.c} pasó a la hoja "Casos retirados"`:`${b.dataset.c} se mantiene en la testsuite`)}
            catch(e){toast(e.message);botones.forEach(x=>x.disabled=false)}
        });
        const con=new Set(ch.items.map(i=>i.caso)),sin=CASOS.filter(c=>!con.has(c.caso));
        $('camSinTb').innerHTML=sin.map(c=>`<tr><td data-l="Caso">${esc(c.caso)}</td><td data-l="Escenario">${esc(c.escenario)}</td><td data-l="Estado">${esc(c.estado)}</td><td data-l="Asignado">${esc(c.asignado||SIN)}</td></tr>`).join('');
        const ver=()=>{const a=!$('camSin').hidden;$('camVer').setAttribute('aria-expanded',String(a));$('camVer').textContent=`${a?'Ocultar':'Ver'} los ${sin.length} sin cambios`};
        $('camSin').hidden=true;$('camVer').hidden=!sin.length;$('camVer').onclick=()=>{$('camSin').hidden=!$('camSin').hidden;ver()};ver();
    }
    $('dlXls').onclick=descargarTestsuite;
    $('dlMd').onclick=()=>location.href=`/api/proyectos/${P.slug}/descargar/md`;

    // ---------------------------------------------------------------- 4. observaciones y aprobación
    const hist=t=>'<ul class="hist">'+String(t||'').split('\n').filter(Boolean).map(l=>{const m=l.match(/^(\d\d\/\d\d\/\d{4})\s*[–-]\s*(.*)$/);return `<li class="${/Levantada/i.test(l)?'lev':''}">${m?`<time>${m[1]}</time>${esc(m[2])}`:esc(l)}</li>`}).join('')+'</ul>';
    let OBS=[];
    function pintarObservaciones(obs){
        OBS=obs;const abiertas=obs.filter(o=>(o.estado||'Abierta')==='Abierta');
        $('odCnt').textContent=obs.length?`${obs.length} observaciones · ${abiertas.length} abiertas`:'Sin observaciones del DFT registradas en la hoja "Observaciones DFT".';
        $('odTb').innerHTML=obs.map(o=>`<tr><td data-l="N°">${o.n}</td><td data-l="Observación"><b>${esc(o.rf)} · ${esc(o.tipo)}</b> · ${esc(o.referencia)}<br>${esc(o.descripcion)}<br><span class="sub">Pregunta: ${esc(o.pregunta)}</span></td>
  <td data-l="Historial">${hist(o.historial)}<div class="oadd"><input placeholder="Respuesta del analista funcional o acuerdo" data-n="${o.n}"><button data-n="${o.n}" data-a="Seguimiento">Agregar</button><button data-n="${o.n}" data-a="Levantada">Levantar</button></div></td>
  <td data-l="Estado"><span class="pill ${o.estado==='Levantada'?'pass':'abi'}">${esc(o.estado||'Abierta')}</span></td></tr>`).join('');
        $('odTb').querySelectorAll('button').forEach(b=>b.onclick=async()=>{
            if(necesitaYo())return;const inp=$('odTb').querySelector(`input[data-n="${b.dataset.n}"]`);
            if(!inp.value.trim()){inp.focus();return toast('Escribe la respuesta o el acuerdo')}
            try{await post(`/api/proyectos/${P.slug}/observacion-dft`,{n:+b.dataset.n,estado:b.dataset.a==='Levantada'?'Levantada':'Abierta',texto:inp.value,analista:yo()});
                pintarObservaciones(await api(`/api/proyectos/${P.slug}/observaciones`));toast('Registrado con fecha')}catch(e){toast(e.message)}});
        const conObs=CASOS.filter(c=>c.observaciones);
        $('ocCnt').textContent=`${conObs.length} casos con observaciones. Para agregar una a otro caso, búscalo en el paso 5 o escribe su ID aquí:`;
        $('ocTb').innerHTML=conObs.map(c=>filaObsCaso(c)).join('')+filaObsCaso({caso:'',observaciones:''});
        $('ocTb').querySelectorAll('button').forEach(b=>b.onclick=()=>agregarObsCaso(b));
        const w=$('openWrap');w.hidden=!abiertas.length;$('openOk').checked=false;
        $('openTxt').textContent=`Hay ${abiertas.length} observaciones del DFT abiertas. Confirmo que el analista funcional aprueba con ellas pendientes.`;
    }
    const filaObsCaso=c=>`<tr><td data-l="Caso">${c.caso?esc(c.caso):'<input class="cid" placeholder="CP..">'}</td><td data-l="Observaciones">${hist(c.observaciones)}<div class="oadd"><input placeholder="Nueva observación, cambio o levantamiento" data-c="${esc(c.caso)}"><button data-c="${esc(c.caso)}" data-t="Observación">Agregar</button><button data-c="${esc(c.caso)}" data-t="Levantada">Levantar</button></div></td></tr>`;
    async function agregarObsCaso(b){
        if(necesitaYo())return;const tr=b.closest('tr');const caso=b.dataset.c||tr.querySelector('.cid')?.value.trim().toUpperCase();
        const inp=tr.querySelector('.oadd input');
        if(!caso||!CASOS.some(c=>c.caso===caso))return toast('Indica un ID de caso existente');
        if(!inp.value.trim())return toast('Escribe la observación');
        try{await post(`/api/proyectos/${P.slug}/observacion-caso`,{caso,texto:inp.value,tipo:b.dataset.t,analista:yo()});toast('Observación registrada con fecha');await mostrarTestsuite()}catch(e){toast(e.message)}
    }
    $('upRev').onclick=()=>{if(!necesitaYo())$('revFi').click()};
    $('revFi').onchange=async()=>{
        const f=$('revFi').files[0];if(!f)return;const fd=new FormData();fd.append('analista',yo());fd.append('archivo',f);
        try{P=await api(`/api/proyectos/${P.slug}/testsuite`,{method:'POST',body:fd});toast('Testsuite revisada cargada');await mostrarTestsuite()}catch(e){toast(e.message)}
        $('revFi').value='';
    };
    $('apr').onclick=async()=>{
        if(necesitaYo())return;
        if(!$('afn').value.trim()){$('afn').focus();return toast('Indica el analista funcional que aprueba')}
        try{P=await post(`/api/proyectos/${P.slug}/aprobar`,{analista_funcional:$('afn').value,registrado_por:yo(),acepta_abiertas:$('openOk').checked});
            toast('Testsuite aprobada');await mostrarTestsuite()}catch(e){toast(e.message)}
    };

    // ---------------------------------------------------------------- 5. automatizar y ejecutar
    async function estadoAutomatizacion(){
        const slug=P.slug,a=await api(`/api/proyectos/${slug}/automatizacion`);
        if(P?.slug!==slug)return;
        $('gen').textContent=P.etapa==='automatizado'?'Regenerar automatización':'Generar automatización';
        if(!a.casos){$('autres').hidden=true;$('genTxt').textContent='Crea un .feature por RF, los datos (.yaml), las consultas (.sql) y la hoja "Pasos automatización".';}
        else{
            $('genTxt').textContent='';$('autres').hidden=false;
            $('autres').innerHTML=`<div class="kpi"><div><b>${a.automatizados}/${a.casos}</b>casos automatizados (K = Si)</div><div><b>${a.pasos_existentes}/${a.pasos_total}</b>frases programadas</div><div><b id="kPend">${a.datos_pendientes.length+a.consultas_pendientes.length}</b>datos/consultas por completar</div></div>
  ${a.pasos_por_programar.length?`<details><summary>${a.pasos_por_programar.length} frases por programar (biblioteca o pasos.py del proyecto)</summary><ul>${a.pasos_por_programar.map(p=>`<li><code>${esc(p)}</code></li>`).join('')}</ul></details>`:''}
`;
        }
        await editorDatos();
        if(P?.slug===slug)filtros();
    }
    let DED={datos:[],consultas:[]};
    async function editorDatos(){
        if(P.etapa!=='automatizado'){$('ded').hidden=true;return}
        const slug=P.slug,ded=await api(`/api/proyectos/${slug}/datos-prueba`);
        if(P?.slug!==slug)return;
        DED=ded;
        const tot=DED.datos.length+DED.consultas.length;
        $('ded').hidden=!tot;if(!tot)return;
        const pend=[...DED.datos,...DED.consultas].filter(x=>x.pendiente).length;
        if($('kPend'))$('kPend').textContent=pend;
        $('dedTxt').textContent=pend?`${pend} de ${tot} por completar`:`Todo completo (${tot})`;
        pintarEditor();
    }
    function pintarEditor(){
        const solo=$('dedSolo').checked;
        const casos=x=>`<span class="cs">Usado en ${x.casos.length} caso${x.casos.length===1?'':'s'}: ${x.casos.slice(0,6).map(esc).join(', ')}${x.casos.length>6?'…':''}</span>`;
        const estado=x=>`<span class="pill ${x.pendiente?'pend':'okp'}">${x.pendiente?'POR_DEFINIR':'Completo'}</span>`;
        const fila=(k,v)=>`<div class="kv"><input placeholder="Etiqueta en pantalla" value="${esc(k)}" data-k><input placeholder="Valor" value="${esc(v)}" data-v><button type="button" class="lnk" data-del aria-label="Quitar campo">Quitar</button></div>`;
        const ds=DED.datos.filter(x=>!solo||x.pendiente).map(d=>`<div class="it"><details><summary>${estado(d)}<b>Dato</b> <code>${esc(d.nombre)}</code>${casos(d)}</summary>
  <form data-tipo="dato" data-n="${esc(d.nombre)}">
    <label>Identificador (texto que ubica el registro en la grilla)<input name="identificador" value="${esc(d.identificador==='POR_DEFINIR'?'':d.identificador)}"></label>
    <label>Consulta que verifica que existe (opcional)<select name="consulta"><option value="">Ninguna</option>${DED.consultas.map(q=>`<option ${q.nombre===d.consulta?'selected':''}>${esc(q.nombre)}</option>`).join('')}</select></label>
    <div><span class="sub">Campos (etiqueta en pantalla y valor)</span><div data-campos>${Object.entries(d.campos).map(([k,v])=>fila(k,v)).join('')||fila('','')}</div><button type="button" class="lnk" data-add>+ Agregar campo</button></div>
    <p class="err" hidden></p><div class="row"><button class="pri">Guardar dato</button></div></form></details></div>`).join('');
        const qs=DED.consultas.filter(x=>!solo||x.pendiente).map(q=>`<div class="it"><details><summary>${estado(q)}<b>Consulta</b> <code>${esc(q.nombre)}</code>${casos(q)}</summary>
  <form data-tipo="consulta" data-n="${esc(q.nombre)}">
    <div class="g3"><label>Esquema de base de datos<input name="esquema" value="${esc(q.esquema==='POR_DEFINIR'?'':q.esquema)}" required></label>
    <label>Resultado esperado<input name="esperado" value="${esc(q.esperado||'>=1')}" placeholder=">=1, ==0, ==3"></label>
    <label>Valor en modo demo<input name="mock" value="${esc(q.mock)}" inputmode="numeric" placeholder="opcional"></label></div>
    <label>Consulta SQL (solo SELECT)<textarea name="sql" spellcheck="false">${esc(q.sql)}</textarea></label>
    <p class="err" hidden></p><div class="row"><button class="pri">Guardar consulta</button></div></form></details></div>`).join('');
        $('dedLst').innerHTML=ds+qs||'<p class="sub">No hay pendientes.</p>';
        $('dedLst').querySelectorAll('[data-add]').forEach(b=>b.onclick=()=>b.previousElementSibling.insertAdjacentHTML('beforeend',fila('','')));
        $('dedLst').onclick=e=>{if(e.target.matches('[data-del]'))e.target.parentElement.remove()};
        $('dedLst').querySelectorAll('form').forEach(f=>f.onsubmit=async e=>{e.preventDefault();if(necesitaYo())return;
            const err=f.querySelector('.err');err.hidden=true;const n=f.dataset.n;let body;
            if(f.dataset.tipo==='dato'){const campos={};f.querySelectorAll('.kv').forEach(r=>{const k=r.querySelector('[data-k]').value.trim();if(k)campos[k]=r.querySelector('[data-v]').value.trim()});
                if(Object.values(campos).some(v=>!v))return(err.textContent='Completa el valor de cada campo o quítalo',err.hidden=false);
                body={identificador:f.identificador.value,consulta:f.consulta.value,campos,analista:yo()}}
            else body={esquema:f.esquema.value,esperado:f.esperado.value,mock:f.mock.value,sql:f.sql.value,analista:yo()};
            try{await api(`/api/proyectos/${P.slug}/datos-prueba/${f.dataset.tipo}/${encodeURIComponent(n)}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
                toast(`${f.dataset.tipo==='dato'?'Dato':'Consulta'} ${n} guardado`);CASOS=await api(`/api/proyectos/${P.slug}/casos`);await editorDatos();pintarLista()}
            catch(x){err.textContent=x.message;err.hidden=false}});
    }
    $('dedSolo').onchange=pintarEditor;
    $('optDemo').addEventListener('change',()=>{if(!$('optDemo').checked)CASOS.forEach(c=>{if((c.pendientes||[]).length)SEL.delete(c.caso)});pintarLista()});

    $('gen').onclick=async()=>{
        $('gen').disabled=true;$('genTxt').textContent='Generando…';
        try{await post(`/api/proyectos/${P.slug}/automatizar`,{});P=await api(`/api/proyectos/${P.slug}`);CASOS=await api(`/api/proyectos/${P.slug}/casos`);await estadoAutomatizacion();toast('Automatización generada')}
        catch(e){toast(e.message);$('genTxt').textContent=''}
        $('gen').disabled=false;
    };

    // filtros
    const pill=e=>`<span class="pill ${e==='PASS'?'okp':e==='FAIL'?'fail':'pend'}">${esc(e)}</span>`;
    function filtros(){
        const rfs=[...new Set(CASOS.map(c=>c.rf))].sort();const fr=$('fRf'),v=fr.value;
        fr.innerHTML='<option value="">Todos los RF</option>'+rfs.map(r=>`<option>${esc(r)}</option>`).join('');fr.value=v;
        const ests=[...new Set(CASOS.map(c=>c.estado||'PENDIENTE'))].sort(),fe=$('fEs'),ve=fe.value;
        fe.innerHTML='<option value="">Todos</option>'+ests.map(e=>`<option>${esc(e)}</option>`).join('');fe.value=ve;
        pintarLista();
    }
    function filtrados(){
        const an=$('fAn').value,rf=$('fRf').value,q=$('fQ').value.trim().toLowerCase(),au=$('fAu').value,es=$('fEs').value;
        const okAu=c=>!au||(au==='pend'?(c.pendientes||[]).length>0:c.automatizado===au);
        return CASOS.filter(c=>(an==='*'||(an===''?!c.asignado:c.asignado===an))&&(!rf||c.rf===rf)&&(!q||(c.caso+' '+c.escenario).toLowerCase().includes(q))&&okAu(c)&&(!es||(c.estado||'PENDIENTE')===es));
    }
    const ABIERTOS=new Set();
    const detalleCaso=c=>`<tr class="det"><td></td><td colspan="7" data-l=""><div class="dg">
  ${c.resultado?`<div><b>Resultado de la última ejecución${c.fin?' ('+esc(c.fin)+')':''}</b><pre>${esc(c.resultado)}</pre></div>`:''}
  ${c.pasos_ejecutados?`<div><b>Pasos ejecutados</b><pre>${esc(c.pasos_ejecutados)}</pre></div>`:''}
  ${c.observaciones?`<div><b>Observaciones (historial con fecha)</b>${hist(c.observaciones)}</div>`:''}
  ${c.evidencia?`<div><b>Evidencias</b><pre>${esc(c.evidencia)}</pre></div>`:''}
  <div class="pau"><b>Pauta o levantamiento</b>
   <textarea rows="2" data-c="${esc(c.caso)}" placeholder="Ej.: usar el nombre del campo como dice el sistema: 'Tipo proyecto' (no 'Tipo de proyecto' del DFT)"></textarea>
   <div class="row" style="margin-top:6px"><button type="button" data-c="${esc(c.caso)}" data-t="Pauta de automatización">Enviar pauta a Claude</button><button type="button" data-c="${esc(c.caso)}" data-t="Observación">Agregar observación</button><button type="button" data-c="${esc(c.caso)}" data-t="Levantada">Levantar</button></div></div>
  </div></td></tr>`;
    function pintarLista(){
        const activo=$('fAn').value!=='*'||$('fRf').value||$('fQ').value.trim()||$('fAu').value||$('fEs').value;
        $('hint').hidden=!!activo;$('lst').hidden=!activo;
        const fs=filtrados();
        $('cnt').textContent=`${fs.length} casos · ${fs.filter(c=>c.automatizado==='Si').length} automatizados · ${SEL.size} seleccionados`;
        $('tb').innerHTML=fs.map(c=>{const pd=(c.pendientes||[]).length,ok=c.automatizado==='Si'&&P.etapa==='automatizado'&&(!pd||$('optDemo').checked);return `<tr class="${SEL.has(c.caso)?'sel':''}"><td><input type="checkbox" data-c="${esc(c.caso)}" ${SEL.has(c.caso)?'checked':''} ${ok?'':`disabled title="${pd?'Completa primero: '+esc(c.pendientes.join(', ')):'Aún tiene pasos por programar'}"`} aria-label="Seleccionar ${esc(c.caso)}"></td>
 <td data-l="Caso">${esc(c.caso)}</td><td data-l="Escenario">${esc(c.escenario)}</td><td data-l="RF">${esc(c.rf)}</td><td data-l="Asignado">${esc(c.asignado||SIN)}</td>
 <td data-l="Automatizado"><span class="pill ${c.automatizado==='Si'?'si':'no'}">${esc(c.automatizado)}</span>${pd?' <span class="pill pend" title="'+esc(c.pendientes.join(', '))+'">Datos pendientes</span>':''}</td><td data-l="Estado">${pill(c.estado)}</td><td data-l="Observaciones">${(c.observaciones||c.resultado)?`<button type="button" class="vob" data-o="${esc(c.caso)}" aria-expanded="${ABIERTOS.has(c.caso)}">${ABIERTOS.has(c.caso)?'Ocultar ▲':'Ver ▼'}</button>`:'<span class="sub">—</span>'}</td></tr>${ABIERTOS.has(c.caso)?detalleCaso(c):''}`}).join('');
        $('tb').querySelectorAll('.vob').forEach(b=>b.onclick=()=>{const k=b.dataset.o;ABIERTOS.has(k)?ABIERTOS.delete(k):ABIERTOS.add(k);pintarLista()});
        $('tb').querySelectorAll('.pau button').forEach(b=>b.onclick=async()=>{if(necesitaYo())return;const ta=b.closest('.pau').querySelector('textarea');
            if(!ta.value.trim()){toast('Escribe la pauta u observación');ta.focus();return}
            try{await post(`/api/proyectos/${P.slug}/observacion-caso`,{caso:b.dataset.c,texto:ta.value,tipo:b.dataset.t,analista:yo()});
                toast(b.dataset.t==='Pauta de automatización'?'Pauta registrada: Claude la aplicará al corregir el caso':'Registrada con fecha en Observaciones');
                CASOS=await api(`/api/proyectos/${P.slug}/casos`);pintarLista()}catch(e){toast(e.message)}});
        $('tb').querySelectorAll('input').forEach(i=>i.onchange=()=>{i.checked?SEL.add(i.dataset.c):SEL.delete(i.dataset.c);pintarLista()});
        const libre=c=>c.automatizado==='Si'&&(!(c.pendientes||[]).length||$('optDemo').checked);const marcables=fs.filter(libre);
        $('all').checked=marcables.length>0&&marcables.every(c=>SEL.has(c.caso));
        $('runSel').disabled=ejecutando||!SEL.size||P.etapa!=='automatizado';
        $('runFail').disabled=ejecutando||!CASOS.some(c=>c.estado==='FAIL'&&c.automatizado==='Si')||P.etapa!=='automatizado';
    }
    $('all').onchange=()=>{filtrados().filter(c=>c.automatizado==='Si'&&(!(c.pendientes||[]).length||$('optDemo').checked)).forEach(c=>$('all').checked?SEL.add(c.caso):SEL.delete(c.caso));pintarLista()};
    $('fAn').onchange=pintarLista;

    // ---------------------------------------------------------------- sugerencias de búsqueda (#fQ + #sug)
    function pintarSugerencias(){
        const q=$('fQ').value.trim().toLowerCase();
        const ul=$('sug');
        if(!q){ul.hidden=true;$('fQ').setAttribute('aria-expanded','false');return}
        const hits=CASOS.filter(c=>(c.caso+' '+c.escenario).toLowerCase().includes(q)).slice(0,12);
        ul.innerHTML=hits.length
        ? hits.map(c=>`<li role="option" data-c="${esc(c.caso)}"><b>${esc(c.caso)}</b>${esc(c.escenario)}<small>${esc(c.rf)} · ${esc(c.estado||'PENDIENTE')}</small></li>`).join('')
        : '<li class="empty">Sin coincidencias</li>';
        ul.hidden=false;$('fQ').setAttribute('aria-expanded','true');
        ul.querySelectorAll('li[data-c]').forEach(li=>li.onclick=()=>{ $('fQ').value=li.dataset.c; ul.hidden=true; $('fQ').setAttribute('aria-expanded','false'); pintarLista(); });
    }
    $('fQ').addEventListener('input',()=>{pintarSugerencias();pintarLista()});
    $('fQ').addEventListener('keydown',e=>{
        const ul=$('sug'),items=[...ul.querySelectorAll('li[data-c]')];
        if(e.key==='Escape'){ul.hidden=true;$('fQ').setAttribute('aria-expanded','false');return}
        if(!items.length)return;
        const cur=items.findIndex(li=>li.getAttribute('aria-selected')==='true');
        if(e.key==='ArrowDown'){e.preventDefault();items.forEach(li=>li.removeAttribute('aria-selected'));items[(cur+1)%items.length].setAttribute('aria-selected','true')}
        if(e.key==='ArrowUp'){e.preventDefault();items.forEach(li=>li.removeAttribute('aria-selected'));items[(cur-1+items.length)%items.length].setAttribute('aria-selected','true')}
        if(e.key==='Enter'&&cur>=0){e.preventDefault();items[cur].click()}
    });
    document.addEventListener('click',e=>{if(!e.target.closest('.srch')){$('sug').hidden=true;$('fQ').setAttribute('aria-expanded','false')}});
    ['fRf','fAu','fEs'].forEach(id=>$(id).addEventListener('change',pintarLista));
    $('clr').onclick=()=>{$('fAn').value='*';$('fRf').value='';$('fQ').value='';$('fAu').value='';$('fEs').value='';$('sug').hidden=true;pintarLista()};

    // ---------------------------------------------------------------- asignación
    $('asgBtn').onclick=async()=>{
        if(necesitaYo())return;
        if(!SEL.size)return toast('Selecciona al menos un caso');
        const asignado=$('asgSel').value;
        try{
            // ⚠️ CONFIRMAR: endpoint de asignación
            await post(`/api/proyectos/${P.slug}/asignar`,{casos:[...SEL],asignado});
            toast(`Asignados ${SEL.size} caso(s) a ${asignado||SIN}`);
            CASOS=await api(`/api/proyectos/${P.slug}/casos`);pintarLista();
        }catch(e){toast(e.message)}
    };

    // ---------------------------------------------------------------- credenciales de la aplicación
    const CK='qa_creds';
    const leerCreds=()=>{try{return JSON.parse(localStorage.getItem(CK)||'{}')}catch{return{}}};
    function pintarCreds(){
        if(CFG.credenciales_solo_runner){
            $('creds').hidden=true;
            $('modCredsRow').hidden=true;
            $('mdlCreds').textContent='Configura las credenciales de WincoreH y BD en tu runner local.';
            return;
        }
        const c=leerCreds(),hay=!!c.url;
        $('creds').hidden=hay;
        $('modCredsRow').hidden=!hay;
        if(hay){
            $('cUrl').value=c.url||'';$('cUser').value=c.user||'';$('cPass').value=c.pass||'';
            $('cDbHost').value=c.dbHost||'';$('cDbPort').value=c.dbPort||'3306';
            $('cDbUser').value=c.dbUser||'';$('cDbPass').value=c.dbPass||'';
        }
    }
    function credsActuales(){
        return {url:$('cUrl').value.trim(),user:$('cUser').value.trim(),pass:$('cPass').value,
            dbHost:$('cDbHost').value.trim(),dbPort:$('cDbPort').value.trim()||'3306',
            dbUser:$('cDbUser').value.trim(),dbPass:$('cDbPass').value};
    }
    $('saveCreds').onclick=()=>{
        const c=credsActuales();
        if(!c.url||!c.user||!c.pass)return toast('URL, usuario y contraseña son obligatorios');
        localStorage.setItem(CK,JSON.stringify(c));toast('Credenciales guardadas en este navegador');pintarCreds();
    };
    $('clearCreds').onclick=()=>{
        if(!confirm('¿Borrar las credenciales guardadas en este navegador?'))return;
        localStorage.removeItem(CK);toast('Credenciales borradas');pintarCreds();
    };
    $('modCreds').onclick=()=>{localStorage.getItem(CK);$('modCredsRow').hidden=true;$('creds').hidden=false;};

    // ---------------------------------------------------------------- ejecución
    function abrirModal(){ $('mdl').classList.add('on'); $('mOk').focus(); }
    function cerrarModal(){ $('mdl').classList.remove('on'); }
    $('mNo').onclick=cerrarModal;

    async function lanzarEjecucion(casos){
        if(necesitaYo())return;
        if(!casos.length)return toast('No hay casos para ejecutar');
        const body={casos,demo:$('optDemo').checked,video:$('optVideo').checked,analista:yo()};
        if(!CFG.credenciales_solo_runner){
            const creds=leerCreds();
            if(!creds.url){$('creds').hidden=false;$('modCredsRow').hidden=true;return toast('Guarda primero las credenciales de la aplicación')}
            body.credenciales=creds;
        }
        $('exec').hidden=false;$('exTit').textContent='Ejecutando casos…';$('exEst').textContent='';$('exRes').innerHTML='';$('exLog').innerHTML='';$('exLinks').innerHTML='';
        $('exBar').style.width='0';$('exCtl').hidden=true;ejecutando=true;pintarLista();
        try{
            // ⚠️ CONFIRMAR: endpoint de ejecución
            ultimoTrabajo=await post(`/api/proyectos/${P.slug}/ejecutar`,body);
            seguirEjecucion();
        }catch(e){ejecutando=false;pintarLista();toast(e.message);$('exTit').textContent='Error';}
    }
    const FIN={terminado:'Ejecución terminada',detenido:'Ejecución detenida',error:'Ejecución con error',interrumpido:'Ejecución interrumpida'};
    function textoEstado(t){
        if(FIN[t.estado])return FIN[t.estado];
        if(t.orden==='detener')return 'Deteniendo…';
        if(t.orden==='pausar')return t.en_pausa||t.estado==='en_cola'?'En pausa':'Pausando: termina el caso en curso…';
        return t.estado==='en_cola'?'En espera del runner…':'Ejecutando…';
    }
    function pintarControles(t){
        $('exCtl').hidden=!!FIN[t.estado];
        $('exPausa').textContent=t.orden==='pausar'?'Continuar':'Pausar';
        $('exPausa').dataset.accion=t.orden==='pausar'?'continuar':'pausar';
        $('exPausa').disabled=$('exStop').disabled=t.orden==='detener';
    }
    async function controlar(accion){
        const id=ultimoTrabajo?.id;if(!id)return;
        $('exPausa').disabled=$('exStop').disabled=true;
        try{await post(`/api/ejecuciones/${id}/control`,{accion})}
        catch(e){toast(e.message)}
        if(ultimoTrabajo?.id===id&&ejecutando)seguirEjecucion();
    }
    $('exPausa').onclick=()=>controlar($('exPausa').dataset.accion);
    $('exStop').onclick=()=>controlar('detener');
    // Al recargar o volver al proyecto, recupera la ejecución que sigue activa.
    async function retomarEjecucion(slug){
        try{
            const ts=await api(`/api/ejecuciones?slug=${encodeURIComponent(slug)}`);
            const t=ts.filter(x=>x.analista===yo()&&['en_cola','tomado','corriendo'].includes(x.estado)).pop();
            if(!t||P?.slug!==slug)return;
            ultimoTrabajo=t;ejecutando=true;$('exLinks').innerHTML='';$('exec').hidden=false;pintarLista();seguirEjecucion();
        }catch(e){toast(e.message)}
    }
    function seguirEjecucion(){
        clearInterval(expoll);
        const id=ultimoTrabajo.id;
        const paso=async()=>{
            try{
                const t=await api(`/api/ejecuciones/${id}`);
                if(ultimoTrabajo?.id!==id||!ejecutando)return;
                const resultados=Object.values(t.resultados||{});
                const total=t.total||t.casos?.length||0,hechos=t.hechos||resultados.length;
                $('exBar').style.width=(total?Math.round(hechos/total*100):0)+'%';
                $('exTit').textContent=textoEstado(t);
                $('exEst').textContent=`${hechos} de ${total} casos`;pintarControles(t);
                $('exRes').innerHTML=resultados.map(r=>`<div class="rc ${esc(r.estado)}" title="${esc(r.detalle||'')}"><span>${esc(r.caso)}</span><b>${esc(r.estado)}</b></div>`).join('');
                $('exLog').innerHTML=(t.log||[]).map(l=>`<p>${esc(l)}</p>`).join('');
                $('exLog').scrollTop=$('exLog').scrollHeight;
                if(FIN[t.estado]){
                    clearInterval(expoll);ejecutando=false;
                    $('exLinks').innerHTML=`<button id="exDlDef">Defectos (.md)</button>`;
                    const b=$('exDlDef');if(b)b.onclick=()=>location.href=`/api/proyectos/${P.slug}/descargar/defectos`;
                    CASOS=await api(`/api/proyectos/${P.slug}/casos`);pintarLista();
                    toast(FIN[t.estado]);
                }
            }catch(e){if(ultimoTrabajo?.id!==id)return;clearInterval(expoll);ejecutando=false;if(P)pintarLista();toast('Se perdió el seguimiento: '+e.message)}
        };
        paso();expoll=setInterval(paso,1500);
    }
    $('runSel').onclick=()=>{
        if(!SEL.size)return toast('Selecciona al menos un caso');
        abrirModal();$('mOk').onclick=()=>{cerrarModal();lanzarEjecucion([...SEL])};
    };
    $('runFail').onclick=()=>{
        const fails=CASOS.filter(c=>c.estado==='FAIL'&&c.automatizado==='Si').map(c=>c.caso);
        if(!fails.length)return toast('No hay casos FAIL automatizados');
        abrirModal();$('mOk').onclick=()=>{cerrarModal();lanzarEjecucion(fails)};
    };
    $('dlDef').onclick=()=>location.href=`/api/proyectos/${P.slug}/descargar/defectos`;

    // ---------------------------------------------------------------- arranque
    document.addEventListener('DOMContentLoaded',init);
}
