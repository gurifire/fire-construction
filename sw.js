// 소방시설 바로알기 서비스 워커
// 저장(캐시)하지 않고 항상 서버의 최신 화면을 그대로 전달합니다. (수정 즉시 반영)
// 인터넷이 끊겼을 때만 안내 문구를 보여 줍니다.
self.addEventListener('install', function(){ self.skipWaiting(); });
self.addEventListener('activate', function(e){ e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', function(e){
  if(e.request.mode!=='navigate') return;
  e.respondWith(fetch(e.request).catch(function(){
    return new Response('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>연결 안 됨</title><body style="margin:0;font-family:sans-serif;background:#0f2441;color:#fff;display:flex;align-items:center;justify-content:center;min-height:100vh;text-align:center;padding:24px;box-sizing:border-box"><div><p style="font-size:22px;font-weight:700;margin:0 0 12px">인터넷에 연결되어 있지 않습니다</p><p style="font-size:17px;line-height:1.6;margin:0 0 24px">와이파이나 데이터가 켜져 있는지<br>확인해 주세요.</p><button onclick="location.reload()" style="font-size:18px;font-weight:700;padding:14px 28px;border:0;border-radius:10px;background:#d4a64a;color:#0f2441">다시 시도</button></div>',{status:503,headers:{'Content-Type':'text/html; charset=utf-8'}});
  }));
});
