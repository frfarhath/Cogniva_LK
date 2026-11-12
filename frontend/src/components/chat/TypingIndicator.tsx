//frontend/src/components/chat/TypingIndicator.tsx
import { motion } from 'framer-motion';

export default function TypingIndicator() {
  return (
    <div className="flex items-end gap-3" role="status">
      <div className="w-8 h-8 rounded-xl bg-brand-gradient flex items-center justify-center text-white text-xs font-bold flex-shrink-0" aria-hidden="true">AI</div>
      <div className="glass rounded-2xl rounded-bl-sm px-5 py-4 flex gap-2 items-center">
        {[0, 1, 2].map((i) => (
          <motion.div key={i} className="w-2 h-2 rounded-full bg-brand-500" aria-hidden="true" animate={{ y: [0, -6, 0] }} transition={{ duration: 0.6, repeat: Infinity, delay: i * 0.15 }} />
        ))}
        <span className="ml-2 text-xs text-slate-400 font-display">Thinking… this can take up to a minute</span>
      </div>
    </div>
  );
}
