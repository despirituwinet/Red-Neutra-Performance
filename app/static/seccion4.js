// Sección 4: revisar observaciones y aprobar la testsuite.
// Recibe de app.js lo que necesita; el resto de la app solo usa pintar(), vaciar() y hist().
function crearSeccion4({$,esc,api,post,toast,proyecto,cambiarProyecto,casos,recargar}){
    const hist=t=>'<ul class="hist">'+String(t||'').split('\n').filter(Boolean).map(l=>{const m=l.match(/^(\d\d\/\d\d\/\d{4})\s*[–-]\s*(.*)$/);return `<li class="${/Levantada/i.test(l)?'lev':''}">${m?`<time>${m[1]}</time>${esc(m[2])}`:esc(l)}</li>`}).join('')+'</ul>';
    // Guarda y refresca la página. app.js recuerda el proyecto; aquí se recuerda la fila para volver a ella.
    const VOLVER='qa_volver';
    async function registrar(b,ruta,datos,aviso){
        const slug=proyecto().slug;b.disabled=true;
        try{await post(`/api/proyectos/${slug}/${ruta}`,datos)}catch(e){b.disabled=false;return toast(e.message)}
        sessionStorage.setItem(VOLVER,JSON.stringify({slug,n:datos.n,aviso}));
        location.reload();
    }
    function volver(){
        const v=JSON.parse(sessionStorage.getItem(VOLVER)||'null');sessionStorage.removeItem(VOLVER);
        if(v?.slug!==proyecto().slug)return;
        ($('odTb').querySelector(`button[data-n="${v.n}"]`)?.closest('tr')||$('c4')).scrollIntoView({block:'center'});
        toast(v.aviso);
    }
    function pintarObservaciones(obs){
        const abiertas=obs.filter(o=>(o.estado||'Abierta')==='Abierta');
        $('odCnt').textContent=obs.length?`${obs.length} observaciones · ${abiertas.length} abiertas`:'Sin observaciones del DFT registradas en la hoja "Observaciones DFT".';
        $('odTb').innerHTML=obs.map(o=>`<tr><td data-l="N°">${o.n}</td><td data-l="Observación"><b>${esc(o.rf)} · ${esc(o.tipo)}</b> · ${esc(o.referencia)}<br>${esc(o.descripcion)}<br><span class="sub">Pregunta: ${esc(o.pregunta)}</span></td>
  <td data-l="Historial">${hist(o.historial)}<div class="oadd"><input placeholder="Respuesta del analista funcional o acuerdo" aria-label="Respuesta a la observación ${o.n}" data-n="${o.n}"><div class="oadd-btns"><button type="button" data-n="${o.n}" data-a="${esc(o.estado||'Abierta')}">Agregar</button>${o.estado==='Levantada'?`<button type="button" data-n="${o.n}" data-a="Abierta" title="Volver a abrir la observación">Abierta</button>`:`<button type="button" class="ok-btn" data-n="${o.n}" data-a="Levantada">Levantar</button>`}</div></div></td>
  <td data-l="Estado"><span class="pill ${o.estado==='Levantada'?'pass':'abi'}">${esc(o.estado||'Abierta')}</span></td></tr>`).join('');
        $('odTb').querySelectorAll('button').forEach(b=>b.onclick=async()=>{
            const inp=$('odTb').querySelector(`input[data-n="${b.dataset.n}"]`);
            if(!inp.value.trim()){inp.focus();return toast('Escribe la respuesta o el acuerdo')}
            await registrar(b,'observacion-dft',{n:+b.dataset.n,estado:b.dataset.a,texto:inp.value},'Registrado con fecha')});
        const conObs=casos().filter(c=>c.observaciones);
        $('ocCnt').textContent=`${conObs.length} casos con observaciones. Para agregar una a otro caso, búscalo en el paso 5 o escribe su ID aquí:`;
        $('ocTb').innerHTML=conObs.map(c=>filaObsCaso(c)).join('')+filaObsCaso({caso:'',observaciones:''});
        $('ocTb').querySelectorAll('button').forEach(b=>b.onclick=()=>agregarObsCaso(b));
        const w=$('openWrap');w.hidden=!abiertas.length;$('openOk').checked=false;
        $('openTxt').textContent=`Hay ${abiertas.length} observaciones del DFT abiertas. Confirmo que el analista funcional aprueba con ellas pendientes.`;
    }
    const filaObsCaso=c=>`<tr><td data-l="Caso">${c.caso?esc(c.caso):'<input class="cid" placeholder="CP..">'}</td><td data-l="Observaciones">${hist(c.observaciones)}<div class="oadd"><input placeholder="Nueva observación, cambio o levantamiento" data-c="${esc(c.caso)}"><div class="oadd-btns"><button type="button" data-c="${esc(c.caso)}" data-t="Observación">Agregar</button><button type="button" class="ok-btn" data-c="${esc(c.caso)}" data-t="Levantada">Levantar</button></div></div></td></tr>`;
    async function agregarObsCaso(b){
        const tr=b.closest('tr');const caso=b.dataset.c||tr.querySelector('.cid')?.value.trim().toUpperCase();
        const inp=tr.querySelector('.oadd input');
        if(!caso||!casos().some(c=>c.caso===caso))return toast('Indica un ID de caso existente');
        if(!inp.value.trim())return toast('Escribe la observación');
        await registrar(b,'observacion-caso',{caso,texto:inp.value,tipo:b.dataset.t},'Observación registrada con fecha');
    }
    $('upRev').onclick=()=>$('revFi').click();
    $('revFi').onchange=async()=>{
        const f=$('revFi').files[0];if(!f)return;const fd=new FormData();fd.append('archivo',f);
        try{cambiarProyecto(await api(`/api/proyectos/${proyecto().slug}/testsuite`,{method:'POST',body:fd}));toast('Testsuite revisada cargada');await recargar()}catch(e){toast(e.message)}
        $('revFi').value='';
    };
    $('apr').onclick=async()=>{
        if(!$('afn').value.trim()){$('afn').focus();return toast('Indica el analista funcional que aprueba')}
        try{$('apr').disabled=true;const p=await post(`/api/proyectos/${proyecto().slug}/aprobar`,{analista_funcional:$('afn').value,acepta_abiertas:$('openOk').checked});
            cambiarProyecto(p);await recargar();toast(p.aviso||'Testsuite aprobada: los casos ya se pueden ejecutar')}catch(e){toast(e.message)}
        $('apr').disabled=false;
    };

    function pintar(obs){
        pintarObservaciones(obs);
        $('c4').classList.remove('off');
        const ap=proyecto().aprobacion;
        $('aprOk').hidden=!ap;
        if(ap)$('aprOk').textContent=`Aprobada el ${ap.fecha} por ${ap.analista_funcional} (registró ${ap.registrado_por}). ${ap.nota||''}`;
        volver();
    }
    function vaciar(){
        ['odCnt','ocCnt','openTxt','aprOk'].forEach(id=>$(id).textContent='');
        ['odTb','ocTb'].forEach(id=>$(id).innerHTML='');
        $('openWrap').hidden=true;$('aprOk').hidden=true;$('afn').value='';$('openOk').checked=false;
    }
    return {pintar,vaciar,hist};
}
