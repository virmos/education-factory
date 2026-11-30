// Install only on a synthetic fixture page. Capture app requests without headers
// or auth responses; no synthetic fixture is evidence of field effectiveness.
(() => {
  if(window.mvcCapture)return 'capture already installed';
  window.mvcCapture={started_at:new Date().toISOString(),synthetic:true,requests:[],errors:[]};
  const original=window.fetch.bind(window);
  window.fetch=async (...args)=>{
    const url=String(args[0]);const started=performance.now();
    const response=await original(...args);
    if(url.includes('/api/v1/')&&!url.includes('/auth/')&&!url.includes('/session')) {
      const record={url,method:args[1]?.method||'GET',request:args[1]?.body?JSON.parse(args[1].body):null,status:response.status,duration_ms:performance.now()-started};
      window.mvcCapture.requests.push(record);
      try{record.response=await response.clone().json();}catch{record.content_type=response.headers.get('content-type');}
    }
    return response;
  };
  window.addEventListener('error',e=>window.mvcCapture.errors.push({message:e.message}));
  return 'synthetic capture installed';
})();
