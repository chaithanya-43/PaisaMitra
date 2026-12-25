// Convert browser audio to 16-bit mono PCM WAV, 16 kHz, no provider secrets.
export async function pcmWav(blob) {
  const ctx = new AudioContext();
  try {
    const source = await ctx.decodeAudioData(await blob.arrayBuffer());
    if (!source.duration || source.duration > 30.5) throw Error('Record a clip under 30 seconds.');
    const frames = Math.min(480000, Math.ceil(source.duration * 16000));
    const offline = new OfflineAudioContext(1, frames, 16000);
    const node = offline.createBufferSource(); node.buffer = source; node.connect(offline.destination); node.start();
    const samples = (await offline.startRendering()).getChannelData(0);
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    const str = (o,s) => [...s].forEach((c,i)=>view.setUint8(o+i,c.charCodeAt(0)));
    str(0,'RIFF');view.setUint32(4,36+samples.length*2,true);str(8,'WAVE');str(12,'fmt ');
    view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,1,true);view.setUint32(24,16000,true);
    view.setUint32(28,32000,true);view.setUint16(32,2,true);view.setUint16(34,16,true);str(36,'data');view.setUint32(40,samples.length*2,true);
    samples.forEach((s,i)=>{s=Math.max(-1,Math.min(1,s));view.setInt16(44+i*2,s<0?s*32768:s*32767,true)});
    return new File([buffer],'recording.wav',{type:'audio/wav'});
  } finally {await ctx.close()}
}
