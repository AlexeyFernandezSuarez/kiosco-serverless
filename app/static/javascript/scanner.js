(() => {
  'use strict';
  const root = document.getElementById('scanner-v2');
  if (!root) return;
  const $ = id => document.getElementById(id);
  const stage=$('scanner-stage'), view=$('scanner-view'), placeholder=$('scanner-placeholder'),
    start=$('scanner-start'), stop=$('scanner-stop'), intro=$('scanner-intro'),
    message=$('message'), result=$('result'), manual=$('manual-form'), input=$('barcode'),
    confirm=$('confirm-sale'), readout=$('scanner-readout'), missing=$('scanner-missing'),
    register=$('register-missing');
  const token=document.querySelector('meta[name="csrf-token"]').content;
  let reader=null, generation=0, busy=false, current='', cameraMode=false;
  function msg(text,kind='info'){message.textContent=text;message.className='scanner-msg flash flash-'+kind;message.hidden=false;}
  function hideMsg(){message.hidden=true;}
  function date(s){return /^\d{4}-\d{2}-\d{2}$/.test(s||'')?s.split('-').reverse().join('/'):s||'';}
  async function api(url,barcode){
    const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':token},body:JSON.stringify({barcode})});
    const data=await response.json().catch(()=>({}));
    if(!response.ok){const err=new Error(data.error||'No pudimos completar la operación.');err.status=response.status;throw err;}
    return data;
  }
  function halt(){generation++;if(reader){reader.stop();reader=null;}readout.hidden=true;}
  function idle(){halt();cameraMode=false;view.hidden=true;placeholder.hidden=false;intro.hidden=false;stop.hidden=true;manual.hidden=false;}
  function freeze(code){halt();cameraMode=true;view.hidden=false;placeholder.hidden=true;intro.hidden=true;stop.hidden=false;manual.hidden=true;readout.hidden=false;$('scanner-read-code').textContent=code;}
  function lock(flag){busy=flag;start.disabled=flag||!window.isSecureContext;stop.disabled=flag;input.disabled=flag;manual.querySelector('button').disabled=flag;}
  function showMissing(code){idle();result.hidden=true;current='';$('missing-code').textContent=code;if(register){const url=new URL(register.href,location.origin);url.searchParams.set('barcode',code);register.href=url.toString();}missing.showModal();}
  async function lookup(raw,fromCamera=false){
    const code=String(raw).trim();if(busy||!code||missing.open)return;
    if(!/^\d{8,14}$/.test(code)){msg('Ingresá un código de barras de 8 a 14 dígitos.','error');return;}
    lock(true);current='';result.hidden=true;input.value=code;confirm.disabled=true;
    if(fromCamera||cameraMode)freeze(code);
    msg('Buscando el código '+code+'…');
    try{
      const data=await api(root.dataset.lookup,code);
      $('result-name').textContent=data.product.name;$('result-price').textContent='$ '+data.product.price_label;
      $('result-stock').textContent=data.stock+' en stock';
      $('result-lot').textContent=data.lot?'Sale el lote que vence el '+date(data.lot.expiry_date)+' (quedan '+data.lot.quantity+').':'Sin lotes disponibles para vender.';
      $('result-expired').hidden=!(data.expired_lots>0);
      if(data.expired_lots>0)$('result-expired').textContent=data.expired_lots+' lote(s) vencido(s) con stock: revisalos antes de vender.';
      current=code;confirm.disabled=!data.lot||data.stock<=0;result.hidden=false;hideMsg();
    }catch(err){if(err.status===404){hideMsg();showMissing(code);}else{idle();msg(err.message,'error');}}
    finally{lock(false);}
  }
  function startCamera(){
    if(busy||reader||missing.open)return;
    if(!window.BarcodeScanner){msg('El lector no cargó. Escribí el código a mano.','error');return;}
    hideMsg();result.hidden=true;current='';cameraMode=true;placeholder.hidden=true;intro.hidden=true;manual.hidden=true;view.hidden=false;stop.hidden=false;readout.hidden=true;
    const g=++generation;
    try{
      reader=window.BarcodeScanner({stage,onCode(code){if(g!==generation||busy)return;lookup(code,true);},onError(error){if(g!==generation)return;idle();msg(window.cameraErrorText?window.cameraErrorText(error):'No pudimos abrir la cámara.','error');}});
      reader.start();
    }catch(error){idle();msg('No pudimos iniciar el lector. Escribí el código a mano.','error');}
  }
  async function sell(){
    if(busy||!current||confirm.disabled)return;
    const code=current;lock(true);confirm.disabled=true;confirm.textContent='Confirmando…';
    try{const data=await api(root.dataset.sale,code);current='';result.hidden=true;idle();input.value='';msg('Venta registrada por $ '+data.sale.revenue_label+' · lote con vencimiento '+date(data.lot.expiry_date)+'.','success');}
    catch(err){current='';result.hidden=true;idle();msg(err.message+' Volvé a buscar el producto antes de intentar otra venta.','error');}
    finally{confirm.textContent='Confirmar venta';lock(false);}
  }
  start.addEventListener('click',startCamera);stop.addEventListener('click',()=>{if(!busy){idle();}});
  manual.addEventListener('submit',e=>{e.preventDefault();lookup(input.value);});confirm.addEventListener('click',sell);
  $('missing-cancel').addEventListener('click',()=>missing.close());missing.addEventListener('close',()=>input.focus({preventScroll:true}));
  let backdrop=false;missing.addEventListener('pointerdown',e=>{backdrop=e.target===missing;});missing.addEventListener('click',e=>{if(backdrop&&e.target===missing){const r=missing.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)missing.close();}backdrop=false;});
  window.addEventListener('pagehide',()=>{idle();current='';result.hidden=true;confirm.disabled=true;});
  if(!window.isSecureContext){start.disabled=true;msg('La cámara necesita HTTPS. Escribí el código a mano.');}
})();
