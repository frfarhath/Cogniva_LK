//frontend/src/pages/EBooksPage.tsx
import { motion } from 'framer-motion';
import { BadgeCheck, Download, ExternalLink, FileDown, GraduationCap, Info, Languages, Library, MousePointerClick, RefreshCw, ShieldCheck, type LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';
import { Card } from '../components/ui/Card';

const EDUPUB_URL = 'http://www.edupub.gov.lk/BooksDownload.php';

const BENEFITS: { icon: LucideIcon; text: string }[] = [
  { icon: BadgeCheck, text: 'Free for all Sri Lankan students' },
  { icon: ShieldCheck, text: 'Official Government textbooks' },
  { icon: Languages, text: 'Available in Sinhala, Tamil and English' },
  { icon: RefreshCw, text: 'Updated editions' },
  { icon: ShieldCheck, text: 'Safe and reliable source' },
];

const STEPS: { icon: LucideIcon; title: string; desc: string }[] = [
  { icon: ExternalLink, title: 'Open the official website', desc: 'Click the download button below to visit the Educational Publications Department portal in a new tab.' },
  { icon: GraduationCap, title: 'Select your Grade', desc: 'Choose the grade level for the textbooks you need.' },
  { icon: Languages, title: 'Choose your Language', desc: 'Pick Sinhala, Tamil or English depending on your medium of instruction.' },
  { icon: FileDown, title: 'Download the PDF textbook', desc: 'Click on the subject to download the official PDF directly from the government site.' },
];

function EdupubLink({ primary = false, children }: { primary?: boolean; children: ReactNode }) {
  return (
    <a
      href={EDUPUB_URL}
      target="_blank"
      rel="noopener noreferrer"
      className={`inline-flex items-center justify-center gap-2 font-display font-semibold transition-all duration-200 select-none hover:scale-[1.02] ${
        primary ? 'bg-brand-gradient text-white shadow-glow hover:opacity-90 px-8 py-4 text-base rounded-2xl' : 'neu text-slate-700 dark:text-slate-200 px-6 py-3 text-sm rounded-2xl'
      }`}
    >
      {children}
    </a>
  );
}

export function EBooksPage() {
  return (
    <div className="max-w-4xl mx-auto flex flex-col gap-6 md:gap-8">
      <motion.section initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} aria-labelledby="ebooks-title" className="bg-white dark:bg-surface-darkcard rounded-3xl p-6 md:p-10 shadow-neu dark:shadow-neu-dark text-center relative overflow-hidden">
        <div className="absolute -top-16 -right-16 w-48 h-48 rounded-full bg-brand-500/10 blur-3xl pointer-events-none" aria-hidden="true" />
        <div className="absolute -bottom-16 -left-16 w-48 h-48 rounded-full bg-violet-500/10 blur-3xl pointer-events-none" aria-hidden="true" />
        <div className="w-16 h-16 rounded-2xl bg-brand-gradient flex items-center justify-center mx-auto mb-5 shadow-glow" aria-hidden="true"><Library size={30} className="text-white" /></div>
        <h1 id="ebooks-title" className="font-display font-bold text-2xl md:text-4xl text-slate-800 dark:text-slate-100 leading-tight">Official Sri Lankan School E-Books</h1>
        <p className="text-slate-500 dark:text-slate-400 mt-3 max-w-2xl mx-auto text-sm md:text-base font-body">Download official school textbooks provided by the Educational Publications Department of Sri Lanka.</p>
        <div className="mt-6 flex justify-center">
          <EdupubLink primary><Download size={18} aria-hidden="true" /> Download Official E-Books</EdupubLink>
        </div>
        <p className="text-xs text-slate-400 mt-3 font-body flex items-center justify-center gap-1"><ExternalLink size={12} aria-hidden="true" /> Opens edupub.gov.lk in a new tab</p>
      </motion.section>

      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} role="note" className="rounded-2xl border border-blue-200 dark:border-blue-500/30 bg-blue-50 dark:bg-blue-500/10 px-5 py-4 flex items-start gap-3">
        <Info size={18} className="text-blue-500 flex-shrink-0 mt-0.5" aria-hidden="true" />
        <p className="text-sm text-blue-700 dark:text-blue-400 font-body leading-relaxed">
          <span className="font-display font-semibold">Note:</span> After downloading a textbook, upload the PDF to one of your collections to chat with it and quiz yourself. Scanned (image-only) PDFs are not supported.
        </p>
      </motion.div>

      <Card>
        <h2 className="font-display font-bold text-lg md:text-xl text-slate-800 dark:text-slate-100 mb-5 flex items-center gap-2"><BadgeCheck size={20} className="text-brand-500" aria-hidden="true" /> Why use official textbooks?</h2>
        <ul className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {BENEFITS.map(({ icon: Icon, text }, i) => (
            <motion.li key={text} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.06 }} className="flex items-start gap-3 bg-slate-50 dark:bg-slate-800/60 rounded-2xl px-4 py-3">
              <div className="w-8 h-8 rounded-xl bg-emerald-100 dark:bg-emerald-500/20 flex items-center justify-center flex-shrink-0" aria-hidden="true"><Icon size={16} className="text-emerald-600 dark:text-emerald-400" /></div>
              <p className="text-sm font-body text-slate-600 dark:text-slate-300 leading-relaxed pt-1">{text}</p>
            </motion.li>
          ))}
        </ul>
      </Card>

      <Card>
        <h2 className="font-display font-bold text-lg md:text-xl text-slate-800 dark:text-slate-100 mb-6 flex items-center gap-2"><MousePointerClick size={20} className="text-brand-500" aria-hidden="true" /> How to Download</h2>
        <ol className="flex flex-col">
          {STEPS.map(({ icon: Icon, title, desc }, i) => (
            <motion.li key={title} initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.08 }} className="flex gap-4">
              <div className="flex flex-col items-center flex-shrink-0">
                <div className="w-10 h-10 rounded-xl bg-brand-gradient flex items-center justify-center shadow-glow text-white font-bold text-sm" aria-hidden="true">{i + 1}</div>
                {i < STEPS.length - 1 && <div className="w-0.5 flex-1 bg-slate-200 dark:bg-slate-700 my-1" style={{ minHeight: 24 }} aria-hidden="true" />}
              </div>
              <div className="pb-6 min-w-0">
                <div className="flex items-center gap-2 mb-1"><Icon size={15} className="text-brand-500 flex-shrink-0" aria-hidden="true" /><p className="font-display font-semibold text-sm md:text-base text-slate-800 dark:text-slate-100">{title}</p></div>
                <p className="text-sm text-slate-500 dark:text-slate-400 font-body leading-relaxed">{desc}</p>
              </div>
            </motion.li>
          ))}
        </ol>
        <div className="flex justify-center mt-2"><EdupubLink><ExternalLink size={16} aria-hidden="true" /> Go to edupub.gov.lk</EdupubLink></div>
      </Card>

      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} role="note" className="rounded-2xl border border-amber-200 dark:border-amber-500/30 bg-amber-50 dark:bg-amber-500/10 px-5 py-4 flex items-start gap-3">
        <Info size={18} className="text-amber-500 flex-shrink-0 mt-0.5" aria-hidden="true" />
        <p className="text-sm text-amber-700 dark:text-amber-400 font-body leading-relaxed">All textbooks are provided by the Educational Publications Department of Sri Lanka. Cogniva LK does not host, modify, redistribute or own these books. All rights belong to the respective copyright holders.</p>
      </motion.div>
    </div>
  );
}
