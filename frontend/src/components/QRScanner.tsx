import React, { useEffect, useRef, useState } from 'react';
import { LocalizedView, translateCurrent } from '../context/LanguageContext';

export const QRScanner: React.FC<{ onScan: (value: string) => void }> = ({ onScan }) => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const onScanRef = useRef(onScan);
  useEffect(() => { onScanRef.current = onScan; }, [onScan]);
  const [active, setActive] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!active) return;
    let stream: MediaStream | undefined;
    let timer = 0;
    let stopped = false;
    const run = async () => {
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new Error('Camera access is unavailable in this browser. Enter the QR value manually.');
        const Detector = (window as any).BarcodeDetector;
        if (!Detector) throw new Error('Built-in QR scanning is unavailable. Enter the value decoded by your device scanner.');
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } } });
        if (stopped) return;
        if (videoRef.current) { videoRef.current.srcObject = stream; await videoRef.current.play(); }
        const detector = new Detector({ formats: ['qr_code'] });
        timer = window.setInterval(async () => {
          if (!videoRef.current || videoRef.current.readyState < 2) return;
          const codes = await detector.detect(videoRef.current);
          if (codes[0]?.rawValue) { onScanRef.current(codes[0].rawValue); setActive(false); }
        }, 350);
      } catch (e) { setError(translateCurrent(e instanceof Error ? e.message : 'Unable to start camera.')); }
    };
    run();
    return () => { stopped = true; window.clearInterval(timer); stream?.getTracks().forEach((track) => track.stop()); };
  }, [active]);
  return <LocalizedView>{(<div className="space-y-2">
    {!active ? <button type="button" onClick={() => { setError(''); setActive(true); }} className="px-3 py-2 rounded-lg border border-warm-border bg-white font-bold">Scan QR with camera</button> : <button type="button" onClick={() => setActive(false)} className="px-3 py-2 rounded-lg bg-gray-100 font-bold">Stop camera</button>}
    {active && <video ref={videoRef} playsInline className="w-full max-w-sm rounded-lg border" />}
    {error && <p className="text-amber-800">{error}</p>}
  </div>)}</LocalizedView>;
};
