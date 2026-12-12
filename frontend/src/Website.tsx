import { useState } from "react";
import {
  ArrowDown,
  ArrowDownRight,
  ArrowRight,
  Coffee,
  CupSoda,
  Menu,
  Package,
  Sparkles,
  X,
} from "lucide-react";
import { Chat } from "./Chat";

const links = [
  ["Our story", "#story"],
  ["Coffee", "#coffee"],
  ["Brew guide", "#guide"],
  ["FAQs", "#faq"],
  ["Staff sign-in", "/staff"],
];
const products = [
  {
    name: "Original cold brew",
    type: "Ready to drink",
    detail: "Coffee and water. Serve chilled, straight or over ice.",
    icon: CupSoda,
  },
  {
    name: "Whole coffee beans",
    type: "Grind fresh",
    detail: "Coarse for French press, medium for drip brewing.",
    icon: Package,
  },
  {
    name: "Instant coffee",
    type: "Just add water",
    detail: "Dissolve the granules in hot water and stir.",
    icon: Coffee,
  },
];
const questions = [
  [
    "How do I store opened cold brew?",
    "Keep it refrigerated at 2–6°C and finish it within seven days of opening.",
  ],
  [
    "How much caffeine is in my coffee?",
    "A 200 ml cold brew bottle has about 150 mg of caffeine. A cup of instant coffee has about 60 mg.",
  ],
  [
    "When will my order arrive?",
    "Orders ship in 1–2 business days. Delivery takes 3–7 business days depending on your pin code.",
  ],
  [
    "How can I check my order status?",
    "Have your order number handy. Brew Buddy can explain how to ask the support team for a status review.",
  ],
];

export function Brand() {
  return (
    <a className="brand" href="/" aria-label="Daily Brew home">
      <Coffee size={25} strokeWidth={1.45} />
      <span>Daily Brew</span>
    </a>
  );
}

export function Website() {
  const [menu, setMenu] = useState(false);
  const [chat, setChat] = useState(false);
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="site-header">
        <div className="shell nav-inner">
          <Brand />
          <button
            className="mobile-toggle icon-button"
            type="button"
            aria-label={menu ? "Close navigation" : "Open navigation"}
            aria-expanded={menu}
            aria-controls="site-nav"
            onClick={() => setMenu(!menu)}
          >
            {menu ? <X /> : <Menu />}
          </button>
          <nav
            id="site-nav"
            aria-label="Main navigation"
            className={menu ? "nav visible" : "nav"}
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                setMenu(false);
                document
                  .querySelector<HTMLButtonElement>(".mobile-toggle")
                  ?.focus();
              }
            }}
          >
            {links.map(([label, href]) => (
              <a key={href} href={href} onClick={() => setMenu(false)}>
                {label}
              </a>
            ))}
            <button
              type="button"
              className="nav-cta"
              onClick={() => {
                setMenu(false);
                setChat(true);
              }}
            >
              Ask Brew Buddy <ArrowDownRight size={15} />
            </button>
          </nav>
        </div>
      </header>
      <main id="main">
        <section className="hero" aria-labelledby="hero-title">
          <div className="shell hero-inner">
            <div className="hero-copy">
              <p className="eyebrow">
                <span /> COFFEE FOR THE EVERYDAY
              </p>
              <h1 id="hero-title">
                Daily <em>Brew.</em>
              </h1>
              <p className="hero-subtitle">
                Make time for <em>good coffee.</em>
              </p>
              <p className="hero-description">
                Cold brew, whole beans and instant coffee. Find your cup and
                make it your own.
              </p>
              <div className="hero-actions">
                <a className="button peach" href="#coffee">
                  Explore our coffee <ArrowRight size={17} />
                </a>
                <a className="text-link" href="#guide">
                  Brewing guide <ArrowDown size={16} />
                </a>
              </div>
            </div>
            <a
              className="hero-scroll"
              href="#story"
              aria-label="Scroll to our story"
            >
              <ArrowDown size={19} />
            </a>
          </div>
        </section>
        <div
          className="marquee"
          aria-label="Cold brew, whole coffee beans, instant coffee, and home brewing"
        >
          <div className="marquee-track" aria-hidden="true">
            {[0, 1, 2, 3].map((i) => (
              <span key={i}>
                <Sparkles /> Cold brew <Sparkles /> Whole coffee beans{" "}
                <Sparkles /> Instant coffee <Sparkles /> Brew at home{" "}
              </span>
            ))}
          </div>
        </div>
        <section id="story" className="section story shell">
          <div
            className="story-photo"
            role="img"
            aria-label="Hand pouring water into a ceramic coffee dripper"
          />
          <div>
            <p className="eyebrow rust">OUR STORY</p>
            <h2>
              Coffee is a <em>daily ritual.</em>
            </h2>
            <p>
              Some days call for a cold brew straight from the fridge. Others
              are for grinding beans or stirring a quick cup. Daily Brew brings
              those everyday rituals together.
            </p>
            <a className="ink-link" href="#coffee">
              Meet the coffees <ArrowDownRight size={18} />
            </a>
          </div>
        </section>
        <section id="coffee" className="coffee-section section">
          <div className="shell">
            <p className="eyebrow rust">THE COFFEE COUNTER</p>
            <h2>
              Find <em>your cup.</em>
            </h2>
            <div className="product-grid">
              {products.map(({ name, type, detail, icon: Icon }) => (
                <article key={name} className="product">
                  <div className="product-symbol">
                    <Icon size={35} strokeWidth={1.15} />
                  </div>
                  <p className="eyebrow rust">{type}</p>
                  <h3>{name}</h3>
                  <p>{detail}</p>
                </article>
              ))}
            </div>
          </div>
        </section>
        <section id="guide" className="section guide">
          <div className="shell">
            <p className="eyebrow">THE BREW GUIDE</p>
            <h2>
              Slow steep. <em>Good coffee.</em>
            </h2>
            <div className="guide-grid">
              <article>
                <h3>Mix</h3>
                <p>
                  Combine one part coarse-ground coffee and eight parts cold
                  water.
                </p>
              </article>
              <article>
                <h3>Steep</h3>
                <p>Leave it in the fridge for 12–16 hours.</p>
              </article>
              <article>
                <h3>Strain</h3>
                <p>
                  Strain before serving. Keep your opened Daily Brew cold brew
                  refrigerated at 2–6°C.
                </p>
              </article>
            </div>
          </div>
        </section>
        <section id="faq" className="section shell faq">
          <div>
            <p className="eyebrow rust">GOOD TO KNOW</p>
            <h2>
              Over a <em>cup.</em>
            </h2>
          </div>
          <div>
            {questions.map(([q, a]) => (
              <details key={q}>
                <summary>{q}</summary>
                <p>{a}</p>
              </details>
            ))}
          </div>
        </section>
        <section id="support" className="support section">
          <div className="shell support-inner">
            <div>
              <h2>
                Here to <em>help.</em>
              </h2>
              <p>Ask Brew Buddy about your coffee, brewing or an order.</p>
            </div>
            <button
              className="button peach"
              type="button"
              onClick={() => setChat(true)}
            >
              Chat with Brew Buddy <Coffee size={19} />
            </button>
          </div>
        </section>
      </main>
      <footer>
        <div className="shell footer-inner">
          <Brand />
          <small>
            Demo only. Products, outlets, inventory and support records are
            synthetic.
          </small>
          <a href="#faq">FAQs</a>
          <a href="/staff">Staff sign-in</a>
          <a href="/third-party-notices.txt">Third-party notices</a>
        </div>
      </footer>
      <Chat open={chat} setOpen={setChat} />
    </>
  );
}
