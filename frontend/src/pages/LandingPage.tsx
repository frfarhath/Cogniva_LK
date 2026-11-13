
// frontend/src/pages/LandingPage.tsx
import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  BrainCircuit,
  CheckCircle2,
  ChevronRight,
  GraduationCap,
  Menu,
  MessageSquareText,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Target,
  TrendingUp,
  X,
} from 'lucide-react';
import { useAuth } from '@clerk/clerk-react';
import { useTheme } from '../theme/ThemeProvider';

const features = [
  {
    icon: MessageSquareText,
    number: '01',
    title: 'Chat with your PDFs',
    description:
      'Ask questions about your study materials and get answers grounded in your documents, with page references.',
  },
  {
    icon: BrainCircuit,
    number: '02',
    title: 'Practice with AI quizzes',
    description:
      'Generate multiple-choice and short-answer questions to test your understanding of each document.',
  },
  {
    icon: Target,
    number: '03',
    title: 'Learn at your own pace',
    description:
      'Focus on individual topics or explore your entire document whenever you need to.',
  },
  {
    icon: TrendingUp,
    number: '04',
    title: 'Track your progress',
    description:
      'Review your attempts, accuracy and topic-level performance to understand where to improve.',
  },
];

function Brand() {
  return (
    <Link to="/" className="flex items-center gap-2.5" aria-label="Cogniva LK home">
      <span className="w-10 h-10 rounded-xl bg-brand-gradient flex items-center justify-center shadow-glow">
        <span className="text-white font-display font-bold text-xl">C</span>
      </span>
      <span className="font-display font-bold text-xl tracking-tight text-slate-800 dark:text-slate-100">
        Cogniva <span className="gradient-text">LK</span>
      </span>
    </Link>
  );
}

function ThemeButton() {
  const { theme, toggleTheme } = useTheme();
  const dark = theme === 'dark';

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={`Switch to ${dark ? 'light' : 'dark'} theme`}
      className="w-10 h-10 rounded-xl flex items-center justify-center text-slate-500 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
    >
      {dark ? <Sun size={19} /> : <Moon size={19} />}
    </button>
  );
}

function StudyIllustration() {
  return (
    <div className="relative w-full max-w-xl mx-auto lg:ml-auto">
      <div className="absolute inset-8 rounded-full bg-brand-500/10 blur-3xl" />

      <div className="relative rounded-[2rem] border border-white/80 dark:border-slate-700 bg-white/80 dark:bg-surface-darkcard/90 p-4 sm:p-6 shadow-neu dark:shadow-neu-dark backdrop-blur-xl">
        <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-700 pb-4">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-brand-gradient flex items-center justify-center">
              <BookOpen size={17} className="text-white" />
            </div>
            <div>
              <p className="text-xs font-bold text-slate-800 dark:text-slate-100">My Study Space</p>
              <p className="text-[10px] text-slate-400">Your learning workspace</p>
            </div>
          </div>
          <span className="text-[10px] font-semibold text-emerald-600 bg-emerald-50 dark:bg-emerald-500/10 dark:text-emerald-400 px-2.5 py-1 rounded-full">
            Learning
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 mt-5">
          <div className="rounded-2xl bg-brand-50 dark:bg-brand-500/10 p-4">
            <div className="w-9 h-9 rounded-xl bg-brand-gradient flex items-center justify-center mb-3">
              <MessageSquareText size={18} className="text-white" />
            </div>
            <p className="text-xs font-bold text-slate-800 dark:text-slate-100">Ask questions</p>
            <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-1">Understand your PDFs</p>
          </div>

          <div className="rounded-2xl bg-violet-50 dark:bg-violet-500/10 p-4">
            <div className="w-9 h-9 rounded-xl bg-violet-500 flex items-center justify-center mb-3">
              <BrainCircuit size={18} className="text-white" />
            </div>
            <p className="text-xs font-bold text-slate-800 dark:text-slate-100">Practice quizzes</p>
            <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-1">Test your knowledge</p>
          </div>
        </div>

        <div className="mt-4 rounded-2xl border border-slate-100 dark:border-slate-700 p-4">
          <div className="flex items-center justify-between mb-4">
            <div>
              <p className="text-xs font-bold text-slate-800 dark:text-slate-100">Your learning journey</p>
              <p className="text-[10px] text-slate-400 mt-1">A little progress every day</p>
            </div>
            <TrendingUp size={19} className="text-brand-500" />
          </div>

          <div className="flex flex-col gap-3">
            {[
              { icon: BookOpen, label: 'Study your documents' },
              { icon: MessageSquareText, label: 'Ask and understand' },
              { icon: BrainCircuit, label: 'Practice what you learn' },
              { icon: Target, label: 'Review your progress' },
            ].map(({ icon: Icon, label }, index) => (
              <div key={label} className="flex items-center gap-3">
                <div className="w-7 h-7 rounded-lg bg-brand-50 dark:bg-brand-500/10 flex items-center justify-center">
                  <Icon size={14} className="text-brand-500" />
                </div>
                <span className="text-xs text-slate-600 dark:text-slate-300 flex-1">{label}</span>
                <CheckCircle2
                  size={15}
                  className={index === 0 ? 'text-emerald-500' : 'text-slate-300 dark:text-slate-600'}
                />
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="absolute -left-3 sm:-left-8 top-1/3 rounded-2xl bg-white dark:bg-slate-800 border border-slate-100 dark:border-slate-700 shadow-xl p-3 flex items-center gap-2 animate-float">
        <div className="w-9 h-9 rounded-xl bg-emerald-100 dark:bg-emerald-500/20 flex items-center justify-center">
          <GraduationCap size={19} className="text-emerald-600 dark:text-emerald-400" />
        </div>
        <div>
          <p className="text-[10px] font-bold text-slate-800 dark:text-slate-100">Keep learning</p>
          <p className="text-[9px] text-slate-400">One step at a time</p>
        </div>
      </div>

      <div className="absolute -right-2 sm:-right-5 bottom-10 rounded-2xl bg-white dark:bg-slate-800 border border-slate-100 dark:border-slate-700 shadow-xl p-3 flex items-center gap-2">
        <Sparkles size={19} className="text-amber-500" />
        <span className="text-[10px] font-bold text-slate-700 dark:text-slate-200">Learn smarter</span>
      </div>
    </div>
  );
}

export function LandingPage() {
  const { isLoaded, isSignedIn } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);

  const startHref = isLoaded && isSignedIn ? '/dashboard' : '/sign-up';

  const closeMenu = () => setMenuOpen(false);

  return (
    <div className="min-h-screen overflow-hidden bg-[#fbfcff] dark:bg-slate-950 text-slate-800 dark:text-slate-100">
      {/* Navigation */}
      <header className="sticky top-0 z-40 border-b border-slate-100/80 dark:border-slate-800 bg-white/85 dark:bg-slate-950/85 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-5 sm:px-8">
          <div className="h-[76px] flex items-center justify-between">
            <Brand />

            <nav className="hidden md:flex items-center gap-8" aria-label="Main navigation">
              <a href="#home" className="text-sm font-semibold text-brand-600 dark:text-brand-400">Home</a>
              <a href="#features" className="text-sm font-medium text-slate-500 dark:text-slate-400 hover:text-brand-500 transition-colors">Features</a>
              <a href="#ebooks" className="text-sm font-medium text-slate-500 dark:text-slate-400 hover:text-brand-500 transition-colors">E-Books</a>
              <a href="#about" className="text-sm font-medium text-slate-500 dark:text-slate-400 hover:text-brand-500 transition-colors">About</a>
            </nav>

            <div className="hidden md:flex items-center gap-3">
              <ThemeButton />
              <Link
                to="/sign-in"
                className="px-4 py-2.5 text-sm font-semibold text-slate-600 dark:text-slate-300 hover:text-brand-500 transition-colors"
              >
                Sign In
              </Link>
              <Link
                to={startHref}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-gradient text-white text-sm font-semibold shadow-glow hover:opacity-90 transition-all"
              >
                {isSignedIn ? 'Dashboard' : 'Get Started'}
                <ArrowRight size={15} />
              </Link>
            </div>

            <div className="flex md:hidden items-center gap-2">
              <ThemeButton />
              <button
                type="button"
                onClick={() => setMenuOpen((open) => !open)}
                aria-label={menuOpen ? 'Close menu' : 'Open menu'}
                aria-expanded={menuOpen}
                className="w-10 h-10 rounded-xl flex items-center justify-center hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                {menuOpen ? <X size={21} /> : <Menu size={21} />}
              </button>
            </div>
          </div>

          {menuOpen && (
            <nav className="md:hidden border-t border-slate-100 dark:border-slate-800 py-4 flex flex-col gap-1" aria-label="Mobile navigation">
              {[
                ['Home', '#home'],
                ['Features', '#features'],
                ['E-Books', '#ebooks'],
                ['About', '#about'],
              ].map(([label, href]) => (
                <a key={label} href={href} onClick={closeMenu} className="px-3 py-3 rounded-xl text-sm font-semibold text-slate-600 dark:text-slate-300 hover:bg-brand-50 dark:hover:bg-brand-500/10">
                  {label}
                </a>
              ))}
              <div className="grid grid-cols-2 gap-2 pt-3">
                <Link to="/sign-in" onClick={closeMenu} className="rounded-xl border border-slate-200 dark:border-slate-700 text-center py-3 text-sm font-semibold">
                  Sign In
                </Link>
                <Link to={startHref} onClick={closeMenu} className="rounded-xl bg-brand-gradient text-white text-center py-3 text-sm font-semibold">
                  {isSignedIn ? 'Dashboard' : 'Get Started'}
                </Link>
              </div>
            </nav>
          )}
        </div>
      </header>

      <main>
        {/* Hero */}
        <section id="home" className="relative">
          <div className="absolute top-0 left-0 right-0 h-[550px] bg-gradient-to-br from-blue-50/80 via-white to-violet-50/70 dark:from-blue-950/20 dark:via-slate-950 dark:to-violet-950/20 pointer-events-none" />

          <div className="relative max-w-7xl mx-auto px-5 sm:px-8 pt-16 pb-20 md:pt-24 md:pb-28 grid lg:grid-cols-2 gap-14 lg:gap-10 items-center">
            <div className="max-w-2xl">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-brand-50 dark:bg-brand-500/10 text-brand-600 dark:text-brand-400 text-xs font-bold mb-7">
                <Sparkles size={14} />
                A smarter way to study
              </div>

              <h1 className="font-display font-extrabold text-[2.7rem] sm:text-5xl lg:text-[3.65rem] leading-[1.12] tracking-tight text-slate-900 dark:text-white">
                Your PDFs.
                <br />
                Your Learning.
                <br />
                <span className="gradient-text">Your Progress.</span>
              </h1>

              <p className="mt-6 text-base sm:text-lg leading-8 text-slate-500 dark:text-slate-400 max-w-xl">
                Turn your study materials into an interactive learning experience.
                Ask questions, practice with quizzes, and understand what you have learned.
              </p>

              <div className="mt-9 flex flex-col sm:flex-row gap-3">
                <Link
                  to={startHref}
                  className="inline-flex items-center justify-center gap-2 px-7 py-4 rounded-2xl bg-brand-gradient text-white font-display font-bold shadow-glow hover:opacity-90 hover:-translate-y-0.5 transition-all"
                >
                  {isSignedIn ? 'Open Dashboard' : 'Get Started'}
                  <ArrowRight size={18} />
                </Link>

                <a
                  href="#features"
                  className="inline-flex items-center justify-center gap-2 px-7 py-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-display font-semibold hover:border-brand-300 transition-colors"
                >
                  Explore Features
                  <ChevronRight size={17} />
                </a>
              </div>

              <div className="mt-9 flex flex-wrap items-center gap-x-6 gap-y-3 text-xs text-slate-400">
                <span className="flex items-center gap-2"><ShieldCheck size={15} className="text-emerald-500" /> Document-grounded answers</span>
                <span className="flex items-center gap-2"><BookOpen size={15} className="text-brand-500" /> Your own study materials</span>
              </div>
            </div>

            <StudyIllustration />
          </div>
        </section>

        {/* Features */}
        <section id="features" className="py-20 md:py-24 bg-white dark:bg-slate-900/50">
          <div className="max-w-7xl mx-auto px-5 sm:px-8">
            <div className="max-w-2xl mx-auto text-center mb-14">
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-brand-500 mb-3">What you can do</p>
              <h2 className="font-display font-bold text-3xl sm:text-4xl text-slate-900 dark:text-white">
                Everything you need to <span className="gradient-text">learn better</span>
              </h2>
              <p className="mt-4 text-sm sm:text-base leading-7 text-slate-500 dark:text-slate-400">
                Bring your learning materials together and turn studying into an active process.
              </p>
            </div>

            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {features.map(({ icon: Icon, number, title, description }) => (
                <article key={number} className="group rounded-3xl p-6 bg-[#fbfcff] dark:bg-slate-800/70 border border-slate-100 dark:border-slate-700 hover:border-brand-200 dark:hover:border-brand-500/40 hover:-translate-y-1 transition-all duration-300">
                  <div className="flex items-center justify-between mb-7">
                    <div className="w-12 h-12 rounded-2xl bg-brand-gradient flex items-center justify-center shadow-glow group-hover:scale-105 transition-transform">
                      <Icon size={22} className="text-white" />
                    </div>
                    <span className="text-xs font-bold text-slate-300 dark:text-slate-600">{number}</span>
                  </div>
                  <h3 className="font-display font-bold text-base text-slate-800 dark:text-slate-100">{title}</h3>
                  <p className="mt-3 text-sm leading-6 text-slate-500 dark:text-slate-400">{description}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* E-books */}
        <section id="ebooks" className="py-20 md:py-24">
          <div className="max-w-7xl mx-auto px-5 sm:px-8">
            <div className="relative overflow-hidden rounded-[2rem] bg-gradient-to-br from-blue-600 to-violet-600 p-8 sm:p-12 lg:p-16 text-white">
              <div className="absolute -right-20 -top-28 w-80 h-80 rounded-full border-[45px] border-white/10" />
              <div className="absolute right-28 -bottom-40 w-80 h-80 rounded-full border-[45px] border-white/10" />

              <div className="relative max-w-2xl">
                <div className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1.5 text-xs font-semibold mb-5">
                  <GraduationCap size={15} />
                  Made for Sri Lankan learners
                </div>

                <h2 className="font-display font-bold text-3xl sm:text-4xl leading-tight">
                  Start with the right learning materials.
                </h2>

                <p className="mt-4 text-sm sm:text-base leading-7 text-white/80 max-w-xl">
                  Find official Sri Lankan school textbooks provided by the Educational Publications Department.
                  Explore available books in Sinhala, Tamil and English.
                </p>

                <div className="mt-8 flex flex-col sm:flex-row gap-3">
                  <a
                    href="http://www.edupub.gov.lk/BooksDownload.php"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-white text-blue-700 font-display font-bold hover:bg-blue-50 transition-colors"
                  >
                    Explore Official E-Books
                    <ArrowRight size={17} />
                  </a>
                  <Link
                    to={startHref}
                    className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-white/10 border border-white/25 text-white font-display font-semibold hover:bg-white/20 transition-colors"
                  >
                    Start Learning
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* About / CTA */}
        <section id="about" className="py-16 md:py-20 bg-white dark:bg-slate-900/50">
          <div className="max-w-4xl mx-auto px-5 text-center">
            <div className="w-14 h-14 rounded-2xl bg-brand-gradient flex items-center justify-center mx-auto shadow-glow mb-6">
              <Sparkles size={25} className="text-white" />
            </div>
            <h2 className="font-display font-bold text-3xl sm:text-4xl text-slate-900 dark:text-white">
              Make every study session count.
            </h2>
            <p className="mt-4 text-slate-500 dark:text-slate-400 leading-7 max-w-2xl mx-auto">
              Organise your PDFs, ask better questions, practise what you learn,
              and build confidence one study session at a time.
            </p>
            <Link
              to={startHref}
              className="mt-8 inline-flex items-center justify-center gap-2 px-8 py-4 rounded-2xl bg-brand-gradient text-white font-display font-bold shadow-glow hover:opacity-90 transition-all"
            >
              {isSignedIn ? 'Go to Dashboard' : 'Create Your Account'}
              <ArrowRight size={18} />
            </Link>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-950">
        <div className="max-w-7xl mx-auto px-5 sm:px-8 py-8 flex flex-col sm:flex-row items-center justify-between gap-5">
          <Brand />
          <p className="text-xs text-slate-400 text-center">
            © {new Date().getFullYear()} Cogniva LK. Learn smarter, every day.
          </p>
          <div className="flex items-center gap-5 text-xs font-semibold text-slate-500 dark:text-slate-400">
            <Link to="/sign-in" className="hover:text-brand-500">Sign In</Link>
            <Link to="/sign-up" className="hover:text-brand-500">Sign Up</Link>
          </div>
        </div>
        <p className="text-[11px] text-center text-slate-400 pb-5 px-5">
          Official textbooks are provided by the Educational Publications Department. All rights belong to their respective owners.
        </p>
      </footer>
    </div>
  );
}
