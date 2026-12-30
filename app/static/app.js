// ============================================================
// app.js — Gestión automatizada QA
// ============================================================
{
    const $=id=>document.getElementById(id);
    const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const toast=m=>{const t=$('toast');t.textContent=m;t.classList.add('on');clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('on'),3200)};
    const SIN='Sin asignar';
    const ESTADOS=['No ejecutado','Passed','Failed','Blocked','Desestimado'];   // los mismos del Excel (app/testsuite.py)
    const DEL_ANALISTA=['Blocked','Desestimado'];   // solo los cambia el analista; esos casos no se ejecutan
    const DEL_RUNNER={PASS:'Passed',FAIL:'Failed',BLOQUEADO:'No se pudo ejecutar'};
    let siguiendo=false,CFG={},P=null,CASOS=[],SEL=new Set(),archivo=null,poll=null,expoll=null,ultimoTrabajo=null,ejecutando=false,ADIC=[],anxEstado=null,DOC=null,NV={dft:null,anx:[],quitar:new Set()};

    async function api(url,opt={}){
        const r=await fetch(url,opt);
        if(r.status===401){location.href='/login';return new Promise(()=>{})}   // venció la sesión
        if(!r.ok){let m=r.statusText;try{const j=await r.json();m=j.detail||m}catch{}throw new Error(typeof m==='string'?m:JSON.stringify(m))}
        return r.status===204?null:(r.headers.get('content-type')||'').includes('json')?r.json():r;
    }
    const post=(url,body)=>api(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const yo=()=>SESION.analista;   // el analista es quien inició sesión, con su usuario de GitHub

    // ---------------------------------------------------------------- motor de análisis
    function motorElegido(){ return document.querySelector('input[name="motor"]:checked')?.value || 'api'; }
    function actualizarMotorTxt(){
        const m = motorElegido(), listo = window.__IA_LISTA__, t = $('motorTxt');
        $('go').textContent = m === 'manual' ? 'Preparar paquete de análisis' : 'Generar testsuite';
        if (!t) return;
        if (m === 'manual') { t.textContent = 'La app prepara un paquete para que lo analices con la IA que prefieras.'; return; }
        if (m === 'api' && !listo) t.textContent = '⚠️ No hay API Key válida. Configúrala en el panel de IA, arriba, o elige otra opción.';
        else if (m === 'api') t.textContent = 'Se usará la API Key guardada. Si falla, el proyecto queda en esperando_manual.';
        else t.textContent = 'Se usará el comando de Claude Code en tu máquina.';
    }
    document.querySelectorAll('input[name="motor"]').forEach(r => r.addEventListener('change', actualizarMotorTxt));
    document.addEventListener('ia:estado', () => actualizarMotorTxt());

    // ---------------------------------------------------------------- inicio
    async function cargarConfig(){
        for(let i=1;;i++){
            try{return await api('/api/config')}
            catch(e){if(i===3)throw e;await new Promise(r=>setTimeout(r,i*500))}
        }
    }
    // Si la configuración no carga, la página sigue funcionando y avisa: antes quedaba sin analistas ni proyectos.
    async function init(){
        try{
            CFG=await cargarConfig();
            const an=$('fAn'),asg=$('asgSel');
            an.add(new Option(SIN,''));CFG.analistas.forEach(a=>{an.add(new Option(a,a));asg.add(new Option(a,a))});asg.add(new Option(SIN,''));
            $('afd').value=CFG.hoy;
            pintarCreds();
        }catch(e){toast('No se cargaron los analistas ni la configuración. Recarga la página (F5). Detalle: '+e.message)}
        const info=$('iaInfo');info.hidden=!puede('ia');
        info.innerHTML=`<span>El análisis del DFT usa el <b>motor seleccionado</b> en el paso 1. Configura la API Key en el panel de IA o usa Claude Code local.</span>`;
        try{await cargarProyectos(localStorage.getItem('qa_proy')||'')}
        catch(e){toast('No se cargaron los proyectos. Recarga la página (F5). Detalle: '+e.message)}
        cmdRunner();
        actualizarMotorTxt();
    }
    function cmdRunner(){$('mdlCmd').textContent=`python -m runner.runner_local --servidor ${location.origin} --analista ${yo()||'TuNombre'}`}

    const rutaTestsuite=slug=>`/api/proyectos/${encodeURIComponent(slug)}/descargar/testsuite`;
    function urlTestsuite(){
        return P?.testsuite && P.slug===$('proy').value ? rutaTestsuite(P.slug) : '';
    }
    function actualizarDescargaTestsuite(){
        $('dlXls').disabled=$('dlXlsTop').disabled=!urlTestsuite();
    }
    function descargarTestsuite(){const url=urlTestsuite();if(url)location.href=url}

    $('dlXlsTop').onclick=descargarTestsuite;

    document.querySelectorAll('.card .plg').forEach(boton=>{
        boton.onclick=()=>{
            const plegada=boton.closest('.card').classList.toggle('plegada');
            boton.setAttribute('aria-expanded',String(!plegada));
            boton.textContent=plegada?'Desplegar ▼':'Contraer ▲';
        };
    });

    async function cargarProyectos(sel){
        const ps=await api('/api/proyectos');const s=$('proy');
        s.innerHTML=`<option value="">${puede('documentos')?'+ Nuevo proyecto':ps.length?'Elige un proyecto':'Sin proyectos asignados'}</option>`+ps.map(p=>`<option value="${esc(p.slug)}">${esc(p.nombre)}${p.codigo?' · '+esc(p.codigo):''}</option>`).join('');
        s.value=ps.some(p=>p.slug===sel)?sel:'';
        s.onchange=()=>abrir(s.value);
        await abrir(s.value);
    }
    // Botón eliminar proyecto: solo con acceso total (el servidor aplica la misma regla)
    $('delProy').onclick=async()=>{
        const s=$('proy'),slug=s.value;
        if(!slug)return;
        if(!confirm(`¿Eliminar el proyecto "${s.selectedOptions[0].text}"? Se borrarán su DFT, testsuite y evidencias. No se puede deshacer.`))return;
        $('delProy').disabled=true;
        try{
            await api(`/api/proyectos/${encodeURIComponent(slug)}`,{method:'DELETE'});
            toast('Proyecto eliminado');
            await cargarProyectos('');
        }catch(e){toast(e.message)}
        $('delProy').disabled=false;
    };

    // Quita de la pantalla los datos del proyecto anterior en las secciones 3, 4 y 5 (no toca lo guardado).
    function vaciarSecciones(){
        ['tsName','genTxt','dedTxt','cnt','exTit','exEst'].forEach(id=>$(id).textContent='');
        ['kpi','prev','autres','dedLst','tb','exRes','exLog','exLinks'].forEach(id=>$(id).innerHTML='');
        ['autres','ded','lst','sug','exCtl'].forEach(id=>$(id).hidden=true);
        S4.vaciar();$('dlMd').hidden=false;$('exBar').style.width='0';
        $('gen').textContent='Generar automatización';$('runSel').disabled=$('runFail').disabled=true;
        anxEstado=null;DOC=null;cerrarVersion();mostrarDocumentos(false);
        $('cam').hidden=true;$('prevBox').hidden=false;['camTb','camSinTb','camKpi','nvTb'].forEach(id=>$(id).innerHTML='');
        $('c3Tit').textContent='Testsuite generada';$('c3Sub').textContent='Revisa el resumen y descarga el Excel';
        DED={datos:[],consultas:[]};ABIERTOS.clear();
    }

    // Deja la página lista para un proyecto nuevo. No borra proyectos ni credenciales guardadas.
    $('limpiar').onclick=async()=>{
        const seguia=ejecutando;
        $('proy').value='';
        await abrir('');
        ['fi','impFi','jsonFi','revFi','anxFi','nvFi','nvAnxFi'].forEach(id=>$(id).value='');
        $('c1err').textContent='';$('fname').textContent='';$('fsize').textContent='';
        $('optDemo').checked=false;$('optVideo').checked=true;$('optVisible').checked=true;
        $('c1').scrollIntoView({behavior:'smooth',block:'start'});$('pNom').focus({preventScroll:true});
        toast(seguia?'Listo para un proyecto nuevo. La ejecución anterior sigue: vuelve a elegir su proyecto para controlarla':'Listo para un proyecto nuevo');
    };

    const ORDEN=['nuevo','procesando','esperando_manual','error','generado','aprobado','automatizado'];
    async function abrir(slug){
        localStorage.setItem('qa_proy',slug);clearInterval(poll);siguiendo=false;
        $('delProy').hidden=!slug||!puede('documentos');
        clearInterval(expoll);ultimoTrabajo=null;ejecutando=false;$('exec').hidden=true;
        ['c2','c3','c4','c5'].forEach(c=>$(c).classList.add('off'));
        P=null;CASOS=[];SEL.clear();vaciarSecciones();
        $('fRf').value='*';
        actualizarDescargaTestsuite();
        if(!slug){$('c1').classList.remove('off');$('pNom').value='';archivo=null;ADIC=[];pintarAdicionales();$('fbox').hidden=true;$('go').disabled=true;$('log').innerHTML='';$('pbar').style.width='0';$('pct').textContent='0%';$('stTxt').textContent='Esperando archivo';$('manual').hidden=true;ICONOS.forEach((_,i)=>$('st'+i).className='st');$('exec').hidden=true;
            $('fAn').value='*';['fQ','fAu','fEs'].forEach(id=>$(id).value='');filtros();return}
        const proyecto=await api(`/api/proyectos/${slug}`);
        if($('proy').value!==slug)return;
        P=proyecto;
        actualizarDescargaTestsuite();
        $('c1').classList.remove('off');$('pNom').value=P.nombre;
        const e=P.etapa;
        if(puede('documentos'))await cargarDocumentos();
        if(P?.slug!==slug)return;
        if(puede('proceso')&&(['procesando','esperando_manual','error'].includes(e)||P.ia_modo!=='importado')){$('c2').classList.remove('off');await progreso()}
        if(P?.slug!==slug)return;
        if(puede('proceso')&&e==='procesando'){siguiendo=true;poll=setInterval(progreso,1500)}
        if(ORDEN.indexOf(e)>=ORDEN.indexOf('generado'))await mostrarTestsuite();
        if(P?.slug===slug&&puede('automatizacion'))await retomarEjecucion(slug);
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
    const TACHO='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5m4-5v5"/></svg>';
    const tacho=(nombre,datos)=>`<button type="button" class="tacho" ${datos} title="Quitar" aria-label="Quitar ${esc(nombre)}">${TACHO}</button>`;
    $('fquitar').innerHTML=TACHO;
    $('fquitar').onclick=()=>{
        if($('pNom').value===archivo?.name.replace(/\.[^.]+$/,''))$('pNom').value='';   // el nombre salió de este archivo
        archivo=null;$('fbox').hidden=true;$('go').disabled=true;$('drop').focus();
    };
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
        $('anxSel').innerHTML=ADIC.map((f,i)=>`<div class="file"><b>${esc(f.name)}</b><span>${peso(f.size)}</span>${tacho(f.name,`data-i="${i}"`)}</div>`).join('');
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
            :`<b>La v${v} parte de la testsuite v${v-1} y solo cambia lo nuevo o corregido</b><ol><li>Comparar con la v${v-1}</li><li>Actualizar testsuite</li><li>Revisar cambios</li><li>Aprobar</li><li>Automatizar</li></ol><p class="sub mt-10">Los casos sin cambios conservan su estado, asignación y observaciones. La v${v-1} queda guardada completa. Si no subes un DFT nuevo, se usa el actual.</p>`;
        pintarVersion();
        const url=(n,t)=>`/api/proyectos/${encodeURIComponent(P.slug)}/version/${n}/${t}`;
        const fila=(x,actual)=>`<tr><td data-l="Versión">v${x.n}${actual?' <span class="pill okp">Actual</span>':''}</td><td data-l="DFT">${x.dft?`<a href="${url(x.n,'dft')}">${esc(x.dft)}</a>`:'Sin DFT'}</td><td data-l="Complementarios">${plural(x.anexos,'archivo','archivos')}</td><td data-l="Testsuite">${x.testsuite?`<a href="${url(x.n,'testsuite')}">Descargar Excel</a>`:'Aún no generada'}</td><td data-l="Fecha">${esc(x.fecha)}<br><span class="sub">${esc(x.analista)}</span></td></tr>`;
        const previas=[...d.versiones].reverse().map(x=>fila(x,d.comparando&&x.n===d.version));
        $('nvTb').innerHTML=(d.comparando?'':fila({n:d.version,dft:d.dft,anexos:d.anexos.length,testsuite:d.testsuite,fecha:d.fecha,analista:d.analista},true))+previas.join('');
    }
    const LECTURA={ok:['okp','Leído'],imagen:['pend','Solo referencia'],sin_lectura:['pend','No se lee'],pendiente:['pend','Por leer']};
    function pintarVersion(){
        const quitar=(t,k,n)=>tacho(n,`data-t="${t}" data-k="${esc(k)}"`);
        $('nvDft').innerHTML=NV.dft?`<div class="file"><b>${esc(NV.dft.name)}</b><span>${peso(NV.dft.size)}</span>${quitar('dft','',NV.dft.name)}</div>`:'';
        const ruta=a=>`/api/proyectos/${encodeURIComponent(P.slug)}/archivo?ruta=${encodeURIComponent('Documento/Anexos/'+a.nombre)}`;
        $('nvAnx').innerHTML=DOC.anexos.filter(a=>!NV.quitar.has(a.id)).map(a=>{const [c,t]=LECTURA[a.lectura]||LECTURA.pendiente;return `<div class="file"><b><a href="${ruta(a)}" download="${esc(a.nombre)}">${esc(a.nombre)}</a> <span class="pill ${c}">${t}</span>${a.detalle?`<br><span class="sub">${esc(a.detalle)}</span>`:''}</b><span>${peso(a.tamano)}</span>${quitar('id',a.id,a.nombre)}</div>`}).join('')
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
        if(!archivo)return;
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
    $('impBtn').onclick=()=>$('impFi').click();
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
            ...ESTADOS.slice(1).map(e=>[e,CASOS.filter(c=>c.estado===e).length])].map(([k,v])=>`<div><b>${v}</b>${k}</div>`).join('');
        $('prev').innerHTML=rfs.map(rf=>CASOS.find(c=>c.rf===rf)).map(c=>`<tr><td data-l="Caso">${esc(c.caso)}</td><td data-l="RF / CA / RN">${esc(c.referencias)}</td><td data-l="Escenario">${esc(c.escenario)}</td><td data-l="Criticidad"><span class="pill ${c.criticidad==='Alta'?'alta':'media'}">${esc(c.criticidad)}</span></td></tr>`).join('');
        $('dlMd').hidden=!DOC?.dft;
        pintarCambios();
        S4.pintar(obs);
        if(puede('automatizacion')&&ORDEN.indexOf(P.etapa)>=ORDEN.indexOf('aprobado')){$('c5').classList.remove('off');await estadoAutomatizacion()}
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
    // La pantalla y la lógica están en seccion4.js
    const S4=crearSeccion4({$,esc,api,post,toast,proyecto:()=>P,cambiarProyecto:p=>{P=p},casos:()=>CASOS,recargar:()=>mostrarTestsuite()});
    const hist=S4.hist;

    // ---------------------------------------------------------------- 5. automatizar y ejecutar
    async function estadoAutomatizacion(){
        const slug=P.slug,a=await api(`/api/proyectos/${slug}/automatizacion`);
        if(P?.slug!==slug)return;
        $('gen').textContent=P.etapa==='automatizado'?'Regenerar automatización':'Generar automatización';
        if(!a.preparada){
            $('autres').hidden=true;
            $('genTxt').textContent=a.casos
                ?'Se preparará en TypeScript al ejecutar o al pulsar Regenerar automatización.'
                :'Genera specs por RF con TypeScript y POM.';
        }
        else{
            $('genTxt').textContent='Generado con TypeScript en casos/playwright · specs, pages y fixtures';
            $('autres').hidden=false;
            $('autres').innerHTML=`<div class="kpi"><div><b>${a.automatizados}/${a.casos}</b>casos automatizados (K = Si)</div><div><b>${a.pasos_existentes}/${a.pasos_total}</b>frases programadas</div><div><b id="kPend">${a.datos_pendientes.length+a.consultas_pendientes.length}</b>datos/consultas por completar</div></div>
  ${a.pasos_por_programar.length?`<details><summary>${a.pasos_por_programar.length} frases por programar en el motor activo</summary><ul>${a.pasos_por_programar.map(p=>`<li><code>${esc(p)}</code></li>`).join('')}</ul></details>`:''}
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
        $('dedLst').querySelectorAll('form').forEach(f=>f.onsubmit=async e=>{e.preventDefault();            const err=f.querySelector('.err');err.hidden=true;const n=f.dataset.n;let body;
            if(f.dataset.tipo==='dato'){const campos={};f.querySelectorAll('.kv').forEach(r=>{const k=r.querySelector('[data-k]').value.trim();if(k)campos[k]=r.querySelector('[data-v]').value.trim()});
                if(Object.values(campos).some(v=>!v))return(err.textContent='Completa el valor de cada campo o quítalo',err.hidden=false);
                body={identificador:f.identificador.value,consulta:f.consulta.value,campos,analista:yo()}}
            else body={esquema:f.esquema.value,esperado:f.esperado.value,mock:f.mock.value,sql:f.sql.value,analista:yo()};
            try{await api(`/api/proyectos/${P.slug}/datos-prueba/${f.dataset.tipo}/${encodeURIComponent(n)}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
                toast(`${f.dataset.tipo==='dato'?'Dato':'Consulta'} ${n} guardado`);CASOS=await api(`/api/proyectos/${P.slug}/casos`);await editorDatos();pintarLista()}
            catch(x){err.textContent=x.message;err.hidden=false}});
    }
    $('dedSolo').onchange=pintarEditor;

    $('gen').onclick=async()=>{
        const slug=P.slug,base='/api/proyectos/'+encodeURIComponent(slug);
        $('gen').disabled=true;$('genTxt').textContent='Generando…';
        try{
            await post(base+'/automatizar',{});
            const [proyecto,casos]=await Promise.all([api(base),api(base+'/casos')]);
            if(P?.slug!==slug)return;
            P=proyecto;CASOS=casos;await estadoAutomatizacion();toast('Automatización generada');
        }catch(e){if(P?.slug===slug){toast(e.message);$('genTxt').textContent=''}}
        finally{$('gen').disabled=false}
    };

    // filtros
    const pill=e=>`<span class="pill ${e==='Passed'?'okp':e==='Failed'?'fail':e==='Desestimado'?'no':'pend'}">${esc(e)}</span>`;
    function filtros(){
        const rfs=[...new Set(CASOS.map(c=>c.rf).filter(Boolean))].sort();
        const fr=$('fRf'),v=fr.value;
        fr.replaceChildren(new Option('Todos los RF','*'),...rfs.map(r=>new Option(r,r)));
        fr.value=rfs.includes(v)?v:'*';
        const ests=[...new Set([...ESTADOS,...CASOS.map(c=>c.estado)])],fe=$('fEs'),ve=fe.value;
        fe.innerHTML='<option value="">Todos</option>'+ests.map(e=>`<option>${esc(e)}</option>`).join('');fe.value=ve;
        pintarLista();
    }
    function filtrados(){
        const an=$('fAn').value,rf=$('fRf').value,q=$('fQ').value.trim().toLowerCase(),au=$('fAu').value,es=$('fEs').value;
        const okAu=c=>!au||(au==='pend'?(c.pendientes||[]).length>0:c.automatizado===au);
        return CASOS.filter(c=>(an==='*'||(an===''?!c.asignado:c.asignado===an))&&(rf==='*'||c.rf===rf)&&(!q||(c.caso+' '+c.escenario).toLowerCase().includes(q))&&okAu(c)&&(!es||c.estado===es));
    }
    const ABIERTOS=new Set();
    const detalleCaso=c=>`<tr class="det"><td></td><td colspan="7" data-l=""><div class="dg">
  ${c.resultado?`<div><b>Resultado de la última ejecución${c.fin?' ('+esc(c.fin)+')':''}</b><pre>${esc(c.resultado)}</pre></div>`:''}
  ${c.pasos_ejecutados?`<div><b>Pasos ejecutados</b><pre>${esc(c.pasos_ejecutados)}</pre></div>`:''}
  ${c.observaciones?`<div><b>Observaciones (historial con fecha)</b>${hist(c.observaciones)}</div>`:''}
  ${c.evidencia?`<div><b>Evidencias</b><pre>${esc(c.evidencia)}</pre></div>`:''}
  <div class="pau"><b>Pauta o levantamiento</b>
   <textarea rows="2" data-c="${esc(c.caso)}" placeholder="Ej.: usar el nombre del campo como dice el sistema: 'Tipo proyecto' (no 'Tipo de proyecto' del DFT)"></textarea>
   <div class="row mt-6"><button type="button" data-c="${esc(c.caso)}" data-t="Pauta de automatización">Enviar pauta a Claude</button><button type="button" data-c="${esc(c.caso)}" data-t="Observación">Agregar observación</button><button type="button" data-c="${esc(c.caso)}" data-t="Levantada">Levantar</button></div></div>
  </div></td></tr>`;
    // Con la testsuite aprobada se ejecuta todo caso programado; si le faltan datos, conserva su estado y el motivo queda en Observaciones.
    const ejecutable=c=>P.etapa==='automatizado'&&c.automatizado==='Si'&&!DEL_ANALISTA.includes(c.estado);
    // Se puede marcar y asignar cualquier caso; al ejecutar solo van los que están listos.
    const listos=()=>CASOS.filter(c=>SEL.has(c.caso)&&ejecutable(c)).map(c=>c.caso);
    function sinCasos(){
        const an=$('fAn').value,rf=$('fRf').value,conRf=rf&&rf!=='*';
        const suyos=an!=='*'&&an!==''?CASOS.filter(c=>c.asignado===an):null;
        if(suyos&&!suyos.length)return `${an} aún no tiene casos asignados en este proyecto.`;
        if(suyos&&conRf&&!suyos.some(c=>c.rf===rf))return `${an} no tiene casos asignados en ${rf}.`;
        return 'Ningún caso cumple con los filtros elegidos.';
    }
    function pintarLista(){
        $('lst').hidden=!P;
        const fs=filtrados();
        $('cnt').textContent=`${fs.length} casos · ${fs.filter(c=>c.automatizado==='Si').length} automatizados · ${SEL.size} seleccionados${SEL.size?` (${plural(listos().length,'listo','listos')} para ejecutar)`:''}`;
        $('tb').innerHTML=fs.map(c=>{const pd=(c.pendientes||[]).length;return `<tr class="${SEL.has(c.caso)?'sel':''}"><td><input type="checkbox" data-c="${esc(c.caso)}" ${SEL.has(c.caso)?'checked':''} aria-label="Seleccionar ${esc(c.caso)}"></td>
 <td data-l="Caso">${esc(c.caso)}</td><td data-l="Escenario">${esc(c.escenario)}</td><td data-l="RF">${esc(c.rf)}</td><td data-l="Asignado">${esc(c.asignado||SIN)}</td>
 <td data-l="Automatizado"><span class="pill ${c.automatizado==='Si'?'si':'no'}">${esc(c.automatizado)}</span>${pd?' <span class="pill pend" title="'+esc(c.pendientes.join(', '))+'">Datos pendientes</span>':''}</td><td data-l="Estado">${pill(c.estado)}</td><td data-l="Observaciones">${(c.observaciones||c.resultado)?`<button type="button" class="vob" data-o="${esc(c.caso)}" aria-expanded="${ABIERTOS.has(c.caso)}">${ABIERTOS.has(c.caso)?'Ocultar ▲':'Ver ▼'}</button>`:'<span class="sub">—</span>'}</td></tr>${ABIERTOS.has(c.caso)?detalleCaso(c):''}`}).join('')||`<tr><td colspan="8" data-l="">${esc(sinCasos())}</td></tr>`;
        $('tb').querySelectorAll('.vob').forEach(b=>b.onclick=()=>{const k=b.dataset.o;ABIERTOS.has(k)?ABIERTOS.delete(k):ABIERTOS.add(k);pintarLista()});
        $('tb').querySelectorAll('.pau button').forEach(b=>b.onclick=async()=>{const ta=b.closest('.pau').querySelector('textarea');
            if(!ta.value.trim()){toast('Escribe la pauta u observación');ta.focus();return}
            try{await post(`/api/proyectos/${P.slug}/observacion-caso`,{caso:b.dataset.c,texto:ta.value,tipo:b.dataset.t,analista:yo()});
                toast(b.dataset.t==='Pauta de automatización'?'Pauta registrada: Claude la aplicará al corregir el caso':'Registrada con fecha en Observaciones');
                CASOS=await api(`/api/proyectos/${P.slug}/casos`);pintarLista()}catch(e){toast(e.message)}});
        $('tb').querySelectorAll('input').forEach(i=>i.onchange=()=>{i.checked?SEL.add(i.dataset.c):SEL.delete(i.dataset.c);pintarLista()});
        $('all').checked=fs.length>0&&fs.every(c=>SEL.has(c.caso));
        $('runSel').disabled=ejecutando||!listos().length;
        $('runSel').title=SEL.size&&!listos().length?'Los casos seleccionados aún no están listos para ejecutar':'';
        $('runFail').disabled=ejecutando||!CASOS.some(c=>c.estado==='Failed'&&c.automatizado==='Si')||P.etapa!=='automatizado';
    }
    $('all').onchange=()=>{filtrados().forEach(c=>$('all').checked?SEL.add(c.caso):SEL.delete(c.caso));pintarLista()};
    $('fAn').onchange=pintarLista;

    // ---------------------------------------------------------------- sugerencias de búsqueda (#fQ + #sug)
    function pintarSugerencias(){
        const q=$('fQ').value.trim().toLowerCase();
        const ul=$('sug');
        if(!q){ul.hidden=true;$('fQ').setAttribute('aria-expanded','false');return}
        const hits=CASOS.filter(c=>(c.caso+' '+c.escenario).toLowerCase().includes(q)).slice(0,12);
        ul.innerHTML=hits.length
        ? hits.map(c=>`<li role="option" data-c="${esc(c.caso)}"><b>${esc(c.caso)}</b>${esc(c.escenario)}<small>${esc(c.rf)} · ${esc(c.estado)}</small></li>`).join('')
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
    $('clr').onclick=()=>{$('fAn').value='*';$('fRf').value='*';$('fQ').value='';$('fAu').value='';$('fEs').value='';$('sug').hidden=true;pintarLista()};

    // ---------------------------------------------------------------- asignación
    $('asgBtn').onclick=async()=>{
        if(!SEL.size)return toast('Selecciona al menos un caso');
        const asignado=$('asgSel').value;
        try{
            // ⚠️ CONFIRMAR: endpoint de asignación
            await post(`/api/proyectos/${P.slug}/asignar`,{casos:[...SEL],asignado});
            toast(`Asignados ${SEL.size} caso(s) a ${asignado||SIN}`);
            SEL.clear();   // para que la siguiente asignación no vuelva a incluir estos casos
            CASOS=await api(`/api/proyectos/${P.slug}/casos`);pintarLista();
        }catch(e){toast(e.message)}
    };

    // ---------------------------------------------------------------- credenciales de la aplicación
    const CK='qa_creds';
    const leerCreds=()=>{try{return JSON.parse(localStorage.getItem(CK))||{}}catch{return{}}};
    function pintarCreds(){
        if(CFG.credenciales_solo_runner){
            $('creds').hidden=true;
            $('mdlCreds').textContent='Configura las credenciales de WincoreH y BD en tu runner local.';
            return;
        }
        const c=leerCreds();
        $('creds').open=!(c.url&&c.user&&c.pass);
        Object.entries({cUrl:'url',cUser:'user',cPass:'pass',cDbHost:'dbHost',cDbPort:'dbPort',cDbUser:'dbUser',cDbPass:'dbPass'})
            .forEach(([id,k])=>$(id).value=c[k]||(k==='dbPort'?'3306':''));
    }
    function credsActuales(){
        return {url:$('cUrl').value.trim(),user:$('cUser').value.trim(),pass:$('cPass').value,
            dbHost:$('cDbHost').value.trim(),dbPort:$('cDbPort').value.trim()||'3306',
            dbUser:$('cDbUser').value.trim(),dbPass:$('cDbPass').value};
    }
    $('saveCreds').onclick=()=>{
        const c=credsActuales();
        if(!c.url||!c.user||!c.pass)return toast('URL, usuario y contraseña son obligatorios');
        if(!/^https?:\/\/\S+$/i.test(c.url))return toast('La URL debe empezar con http:// o https://');
        localStorage.setItem(CK,JSON.stringify(c));pintarCreds();$('credResumen').focus();
        toast('Credenciales guardadas en este navegador');
    };
    $('clearCreds').onclick=()=>{
        if(!confirm('¿Borrar las credenciales guardadas en este navegador?'))return;
        localStorage.removeItem(CK);toast('Credenciales borradas');pintarCreds();
    };

    // ---------------------------------------------------------------- ejecución
    function abrirModal(casos,omitidos=0){
        $('mdlRunner').hidden=CFG.ejecucion_en_este_equipo||(CFG.servidor_ejecuta&&!$('optVisible').checked);
        const n=$('optDemo').checked?0:CASOS.filter(c=>casos.includes(c.caso)&&(c.pendientes||[]).length).length;
        const om=omitidos?`Se ejecutará${casos.length===1?'':'n'} ${plural(casos.length,'caso','casos')}. Se omite${omitidos===1?'':'n'} ${plural(omitidos,'caso seleccionado','casos seleccionados')} por no estar listos (pasos por programar, Blocked o Desestimado). `:'';
        $('mdlPend').hidden=!n&&!om;$('mdlPend').textContent=om+(n?`${plural(n,'caso seleccionado tiene','casos seleccionados tienen')} datos por completar: la ejecución se detendrá en ese dato, el estado no cambiará y el motivo quedará en Observaciones.`:'');
        $('mdl').classList.add('on'); $('mOk').focus();
    }
    function cerrarModal(){ $('mdl').classList.remove('on'); }
    $('mNo').onclick=cerrarModal;

    async function lanzarEjecucion(casos){
        if(!casos.length)return toast('No hay casos para ejecutar');
        const slug=P.slug,base='/api/proyectos/'+encodeURIComponent(slug);
        const body={casos,demo:$('optDemo').checked,video:$('optVideo').checked,visible:$('optVisible').checked,analista:yo()};
        if(!CFG.credenciales_solo_runner&&!body.demo){
            const c=leerCreds();
            if(!c.url){$('creds').open=true;$('creds').scrollIntoView({block:'center'});$('cUrl').focus();return toast('Guarda primero las credenciales de la aplicación')}
            // Nombres que usan el servidor y el runner. Los vacíos no se envían.
            body.credenciales=Object.fromEntries(Object.entries({BASE_URL:c.url,APP_USER:c.user,APP_PASSWORD:c.pass,
                DB_HOST:c.dbHost,DB_PORT:c.dbPort,DB_USER:c.dbUser,DB_PASSWORD:c.dbPass}).filter(([,v])=>v));
        }
        $('exec').hidden=false;$('exTit').textContent='Ejecutando casos…';$('exEst').textContent='';$('exRes').innerHTML='';$('exLog').innerHTML='';$('exLinks').innerHTML='';
        $('exBar').style.width='0';$('exCtl').hidden=true;ejecutando=true;pintarLista();
        try{
            const trabajo=await post(base+'/ejecutar',body);
            if(P?.slug!==slug)return;
            ultimoTrabajo=trabajo;seguirEjecucion();
        }catch(e){
            if(P?.slug!==slug)return;
            ejecutando=false;pintarLista();toast(e.message);$('exTit').textContent='Error';
            try{
                const [proyecto,casosActuales]=await Promise.all([api(base),api(base+'/casos')]);
                if(P?.slug!==slug)return;
                P=proyecto;CASOS=casosActuales;await estadoAutomatizacion();
            }catch{}
        }
    }
    const FIN={terminado:'Ejecución terminada',detenido:'Ejecución detenida',error:'Ejecución con error',interrumpido:'Ejecución interrumpida'};
    function textoEstado(t){
        if(FIN[t.estado])return FIN[t.estado];
        if(t.orden==='detener')return 'Deteniendo…';
        if(t.orden==='pausar')return t.en_pausa||t.estado==='en_cola'?'En pausa':'Pausando: termina el caso en curso…';
        if(t.estado==='en_cola')return t.modo==='servidor'?'Iniciando Playwright Test…':'En espera del runner con Playwright Test…';
        return 'Ejecutando…';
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
    // Recupera la ejecución activa o la última que tiene un reporte.
    async function retomarEjecucion(slug){
        try{
            const ts=await api(`/api/ejecuciones?slug=${encodeURIComponent(slug)}`);
            const propios=ts.filter(x=>x.analista===yo()).reverse();
            const activa=propios.find(x=>['en_cola','tomado','corriendo'].includes(x.estado));
            const t=activa||propios.find(x=>x.resumen?.reporte_nativo||x.reporte);
            if(!t||P?.slug!==slug)return;
            ultimoTrabajo=t;ejecutando=true;$('exLinks').innerHTML='';$('exec').hidden=false;pintarLista();
            seguirEjecucion(!!activa);
        }catch(e){toast(e.message)}
    }
    function seguirEjecucion(notificar=true){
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
                $('exRes').innerHTML=resultados.map(r=>`<div class="rc ${esc(r.estado.toLowerCase())}" title="${esc(r.detalle||'')}"><span>${esc(r.caso)}</span><b>${esc(DEL_RUNNER[r.estado]||r.estado)}</b></div>`).join('');
                $('exLog').innerHTML=(t.log||[]).map(l=>`<p>${esc(l)}</p>`).join('');
                $('exLog').scrollTop=$('exLog').scrollHeight;
                if(FIN[t.estado]){
                    clearInterval(expoll);ejecutando=false;
                    $('exLinks').innerHTML=`<button id="exDlDef">Defectos (.md)</button>`;
                    if(t.resumen?.reporte_nativo||t.reporte){
                        const informe=document.createElement('a');
                        const base='/api/proyectos/'+encodeURIComponent(t.slug);
                        informe.textContent=t.resumen?.reporte_nativo?'Ver reporte de Playwright':'Ver reporte';
                        informe.href=t.resumen?.reporte_nativo
                            ?base+'/reporte-playwright/'+encodeURIComponent(t.id)+'/index.html'
                            :base+'/archivo?'+new URLSearchParams({ruta:t.reporte});
                        informe.target='_blank';informe.rel='noopener';
                        $('exLinks').prepend(informe);
                    }
                    const b=$('exDlDef');if(b)b.onclick=()=>location.href=`/api/proyectos/${P.slug}/descargar/defectos`;
                    CASOS=await api(`/api/proyectos/${P.slug}/casos`);pintarLista();
                    if(notificar)toast(FIN[t.estado]);
                }
            }catch(e){if(ultimoTrabajo?.id!==id)return;clearInterval(expoll);ejecutando=false;if(P)pintarLista();toast('Se perdió el seguimiento: '+e.message)}
        };
        paso();expoll=setInterval(paso,1500);
    }
    $('runSel').onclick=()=>{
        if(!SEL.size)return toast('Selecciona al menos un caso');
        const casos=listos();
        abrirModal(casos,SEL.size-casos.length);$('mOk').onclick=()=>{cerrarModal();lanzarEjecucion(casos)};
    };
    $('runFail').onclick=()=>{
        const fails=CASOS.filter(c=>c.estado==='Failed'&&c.automatizado==='Si').map(c=>c.caso);
        if(!fails.length)return toast('No hay casos Failed automatizados');
        abrirModal(fails);$('mOk').onclick=()=>{cerrarModal();lanzarEjecucion(fails)};
    };
    $('dlDef').onclick=()=>location.href=`/api/proyectos/${P.slug}/descargar/defectos`;

    // ---------------------------------------------------------------- arranque
    document.addEventListener('DOMContentLoaded',init);
}
