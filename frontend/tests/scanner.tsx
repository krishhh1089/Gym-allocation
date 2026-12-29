import React from "react";
import {createRoot} from "react-dom/client";
import {flushSync} from "react-dom";
import {QRCodeCanvas} from "qrcode.react";
import {startScanner,isPass} from "../src/scanner";
const token="a".repeat(43);
const display=document.querySelector("#result")!;
const video=document.querySelector("video")!;
const root=createRoot(document.querySelector("#sample")!);
flushSync(()=>root.render(<QRCodeCanvas size={320} marginSize={4} value={token}/>));
const canvas=document.querySelector("canvas")!;
const stream=canvas.captureStream(12);
const timer=setInterval(()=>canvas.getContext("2d")!.drawImage(canvas,0,0),100);
let scans=0;
const stop=startScanner(video,value=>{
 scans++;
 clearInterval(timer);
 display.textContent=value===token && scans===1 && !isPass("invalid") && stream.getTracks().every(t=>t.readyState==="ended")
   ?"PASS • video QR decoded once, invalid format rejected, camera tracks stopped":"FAIL";
},msg=>display.textContent=msg,async()=>stream);
document.querySelector("#hardware")!.addEventListener("click",async()=>{
 stop();clearInterval(timer);
 try {
 const live=await navigator.mediaDevices.getUserMedia({video:true,audio:false});
 try{
 video.srcObject=live;await video.play();
 display.textContent=video.videoWidth>0?"PASS • physical video received, camera stopped":"FAIL • no frames";
 }finally{live.getTracks().forEach(t=>t.stop());video.srcObject=null;}
 }catch{display.textContent="Camera inaccessible or permission denied";}
});
