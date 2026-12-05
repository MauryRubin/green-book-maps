// Snippets run with the built-in browser's javascript_tool. Run each block as its own javascript_exec call.
// Open the tab first with preview_start on the chosen source's own origin (see references/lidar-sources.md)
// so the DEM fetch is same-origin:
//   ontario : https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/Elevation/Ontario_DTM_LidarDerived/ImageServer?f=json
//   usgs    : https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer?f=json
//   nrcan   : https://datacube.services.geo.ca/ows/elevation?service=WCS&request=GetCapabilities&version=1.1.1
//   any other ArcGIS ImageServer: its own .../ImageServer?f=json  (use SRC='arcgis' + BASE)

// ---- 1. OSM features near a green (edit LAT/LON). Overpass allows cross-origin calls from any tab ----
const LAT=43.89197, LON=-79.49447;
const q=`[out:json][timeout:60];
(way(around:120,${LAT},${LON})["golf"~"green|bunker|hole|fairway|tee"];way(around:120,${LAT},${LON})["natural"="sand"];);
out geom tags;`;
let out=[];
for (const ep of ['https://maps.mail.ru/osm/tools/overpass/api/interpreter','https://overpass.private.coffee/api/interpreter','https://overpass-api.de/api/interpreter']) {
 try { const ctl=new AbortController(); setTimeout(()=>ctl.abort(),25000);
  const r=await fetch(ep+'?data='+encodeURIComponent(q),{signal:ctl.signal}); const t=await r.text();
  out.push(ep+' '+r.status+' '+t.length); if(r.ok && t.startsWith('{')){window._osm=JSON.parse(t);break;} } catch(e){out.push(ep+' ERR '+e.message)}
}
[out,(window._osm?window._osm.elements:[]).map(e=>({id:e.id,tags:e.tags,g:e.geometry.map(p=>[+p.lat.toFixed(6),+p.lon.toFixed(6)])}))]

// ---- 2. DEM crop around the green centre, any source, any UTM zone ----
// Fill CX/CY/EPSG from `python3 -I scripts/locate.py` (NAD83 / UTM, EPSG 269xx).
// SRC: 'ontario' (0.5 m), 'usgs' (3DEP, 1 m), 'nrcan' (HRDEM Mosaic, 1 m), or 'arcgis' with BASE set to any ImageServer.
// Z_TO_M: 1 for metres (all three built-in sources); 0.3048006096 for US survey feet, 0.3048 for int'l feet.
// Encoding: CH base-36 chars per pixel = centimetres above the crop minimum, all-'z' = no data.
// CH is 2 when relief ≤ 12.9 m, else 3. Put CH into the config as dem.chars.
const SRC='usgs', BASE='', CX=404980, CY=3707520, EPSG=26917, H=25, Z_TO_M=1;
const RES = SRC==='ontario' ? 0.5 : 1.0, N=Math.round(2*H/RES);
const URLS={ontario:'https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/Elevation/Ontario_DTM_LidarDerived/ImageServer',
            usgs:'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer'};
function readTiff(b){ // minimal reader: uncompressed float32 GeoTIFF, tiled or stripped, either byte order
 const v=new DataView(b),le=v.getUint16(0)===0x4949,u16=o=>v.getUint16(o,le),u32=o=>v.getUint32(o,le),sz={1:1,2:1,3:2,4:4,5:8,11:4,12:8,16:8};
 const ifd=u32(4),T={}; for(let i=0;i<u16(ifd);i++){const e=ifd+2+i*12,tag=u16(e),ty=u16(e+2),c=u32(e+4),off=sz[ty]*c<=4?e+8:u32(e+8),a=[];
  for(let k=0;k<Math.min(c,4096);k++){const o=off+k*sz[ty];a.push(ty===3?u16(o):ty===4?u32(o):ty===12?v.getFloat64(o,le):ty===16?Number(v.getBigUint64(o,le)):v.getUint8(o))}T[tag]=a}
 const W=T[256][0],Ht=T[257][0]; if((T[259]||[1])[0]!==1) throw 'compressed TIFF ('+T[259][0]+') not supported'; if(T[258][0]!==32) throw 'not float32';
 const d=new Float32Array(W*Ht),rd=o=>v.getFloat32(o,le);
 if(T[322]){const tw=T[322][0],th=T[323][0],ac=Math.ceil(W/tw);T[324].forEach((o,t)=>{const tx=(t%ac)*tw,ty=Math.floor(t/ac)*th;
   for(let y=0;y<th;y++)for(let x=0;x<tw;x++){const X=tx+x,Y=ty+y;if(X<W&&Y<Ht)d[Y*W+X]=rd(o+4*(y*tw+x))}})}
 else{const rps=(T[278]||[Ht])[0];T[273].forEach((o,s)=>{for(let k=0;k<rps*W&&s*rps*W+k<W*Ht;k++)d[s*rps*W+k]=rd(o+4*k)})}
 return {W,H:Ht,scale:T[33550],tie:T[33922],data:d}}
async function get(u){let r,b,log=[];for(let i=0;i<4;i++){try{const c=new AbortController();setTimeout(()=>c.abort(),45000);
  r=await fetch(u,{signal:c.signal});b=await r.arrayBuffer();log.push(r.status);if(r.ok)return [b,log]}catch(e){log.push(e.message)}
  await new Promise(z=>setTimeout(z,2500))} throw 'fetch failed '+log}   // USGS returns intermittent 502s: retried here
let f,info,log;
if(SRC==='nrcan'){ // WCS 1.1.1 bbox is pixel CENTRES: shrink by RES/2 so the grid's corner lands exactly on CX±H
 const crs=`urn:ogc:def:crs:EPSG::${EPSG}`,h=RES/2;
 const [b,l]=await get(`https://datacube.services.geo.ca/ows/elevation?SERVICE=WCS&VERSION=1.1.1&REQUEST=GetCoverage&FORMAT=image/geotiff&IDENTIFIER=dtm&BOUNDINGBOX=${CX-H+h},${CY-H+h},${CX+H-h},${CY+H-h},${crs}&GRIDBASECRS=${crs}&GRIDOFFSETS=${RES},-${RES}`);
 const t=readTiff(b); log=l; f=Array.from(t.data);
 info={size:[t.W,t.H],scale:t.scale&&t.scale.slice(0,2),corner:t.tie&&[t.tie[3]-(CX-H),t.tie[4]-(CY+H)]}; // corner should be [0,0]
 if(t.W!==N||t.H!==N) throw 'got '+t.W+'x'+t.H+' not '+N;
}else{
 const base=SRC==='arcgis'?BASE:URLS[SRC];
 const [b,l]=await get(base+`/exportImage?bbox=${CX-H},${CY-H},${CX+H},${CY+H}&bboxSR=${EPSG}&imageSR=${EPSG}&size=${N},${N}&format=bsq&pixelType=F32&noData=-9999&interpolation=RSP_NearestNeighbor&f=image`);
 log=l; if(b.byteLength<N*N*4) throw 'short response: '+new TextDecoder().decode(b.slice(0,300));
 f=Array.from(new Float32Array(b,0,N*N)); info={bytes:b.byteLength};
}
f=f.map(v=>(v>-1000&&v<10000&&isFinite(v))?v*Z_TO_M:NaN);   // no-data values (-9999, -32767, ...) → NaN
const ok=f.filter(v=>!isNaN(v)), cover=ok.length/(N*N);
// native resolution check: runs of identical neighbouring values in a nearest-neighbour grid
const runs=[];for(let i=0;i<N;i++){let k=1;for(let j=1;j<N;j++){if(f[i*N+j]===f[i*N+j-1])k++;else{runs.push(k);k=1}}} runs.sort((a,b)=>a-b);
const nativeM=runs.length?runs[runs.length>>1]*RES:NaN;
const mn=Math.min(...ok),mx=Math.max(...ok),CH=(mx-mn)<=12.94?2:3,ND='z'.repeat(CH),CAP=36**CH-2;
window._crop=f.map(v=>isNaN(v)?ND:Math.min(CAP,Math.round((v-mn)*100)).toString(36).padStart(CH,'0')).join('');
let cs=0; for(let i=0;i<window._crop.length;i+=CH) cs+=parseInt(window._crop.slice(i,i+CH),36);
({src:SRC,http:log,info,res_m:RES,N,coverage:+cover.toFixed(3),native_res_m:nativeM,min:+mn.toFixed(2),max:+mx.toFixed(2),chars:CH,length:window._crop.length,checksum:cs})
// STOP if coverage < 0.9 (no LiDAR here) or native_res_m > 2 (coarse fill, e.g. 3DEP 10 m / Alaska IfSAR): try the next source.

// ---- 3. Read the crop out — compressed (preferred: ~half the characters to copy) ----
// Run once, then read window._z in ≤9,000-char slices (window._z.slice(0,9000), …) and Write each slice to its own file.
// Decode + verify in the workspace: python3 -I scripts/decode_crop.py OUT.dem.txt --chars CH --checksum CS piece*.txt
const CHR=2;  // ← set to snippet 2's `chars`
const nn=window._crop.length/CHR, arr=new Int32Array(nn); let pv=0;
for(let i=0;i<nn;i++){const v=parseInt(window._crop.slice(CHR*i,CHR*i+CHR),36); arr[i]=v-pv; pv=v}
const zs=new CompressionStream('deflate-raw'); const zw=zs.writable.getWriter(); zw.write(new Uint8Array(arr.buffer)); zw.close();
const zb=new Uint8Array(await new Response(zs.readable).arrayBuffer()); let bs=''; for(const x of zb) bs+=String.fromCharCode(x);
window._z=btoa(bs); window._z.length
// Uncompressed fallback: window._crop.slice(0,5000), 5000-10000, … copied exactly into files and concatenated.

// ---- 4. Aerial photo capture for trace_green.py (colour left, near-infrared right, on a black page) ----
// Open the tab on the photo service's own origin first (preview_start):
//   Ontario : https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2023to2027/ImageServer?f=json
//             (same tab also serves '2018' = GEO_Imagery_Data_Service_2018to2022 — capture both, the 2-year vote is best)
//   US      : https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer?f=json   (one year, 0.3–0.6 m)
// Then: run this, take a screenshot at scale 0.3 to read the coordinate frame, then `zoom` the region
// [0,0,frameWidth,frameHeight·0.7] at scale 1. The tool result names the saved file ("[Image source: …png]"):
// copy it into the job folder (cp) and pass it to trace_green.py with --cap. H=22 m suits greens up to ~40 m across.
const SRC='ontario2023', CX=621120, CY=4860900, EPSG=26917, H=22;
const SVC={ontario2023:'https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2023to2027/ImageServer',
           ontario2018:'https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2018to2022/ImageServer',
           naip:'https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer'}[SRC];
const mk=b=>SVC+`/exportImage?bbox=${CX-H},${CY-H},${CX+H},${CY+H}&bboxSR=${EPSG}&imageSR=${EPSG}&size=500,500&format=jpg&compressionQuality=95&bandIds=${b}&interpolation=RSP_BilinearInterpolation&f=image`;
const [ia,ib]=await Promise.all([fetch(mk('0,1,2')).then(r=>r.blob()),fetch(mk('3')).then(r=>r.blob())]);
document.documentElement.style.cssText='margin:0;background:#000'; document.body.style.cssText='margin:0;background:#000;overflow:hidden';
document.body.innerHTML=`<img src="${URL.createObjectURL(ia)}" style="position:absolute;left:0;top:0;width:500px;height:500px"><img src="${URL.createObjectURL(ib)}" style="position:absolute;left:510px;top:0;width:500px;height:500px">`;
[ia.size, ib.size, innerWidth, innerHeight]   // don't await image decode: it can hang while the pane is hidden
