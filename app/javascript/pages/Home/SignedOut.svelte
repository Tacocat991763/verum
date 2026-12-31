<script module lang="ts">
  import MarketingLayout from "../../layouts/MarketingLayout.svelte";
  export const layout = MarketingLayout;
</script>

<script lang="ts">
  import { Link } from "@inertiajs/svelte";
  import { staticPages } from "../../api";

  type FlashMessage = { message: string; class_name: string };

  let {
    flash = [],
    page_title,
  }: { flash?: FlashMessage[]; page_title: string } = $props();

  const timeline = [
    { when: "2:00–2:05", what: "You write a prompt", counts: true },
    {
      when: "2:05–2:25",
      what: "Agent works while you're elsewhere",
      counts: false,
    },
    {
      when: "2:25–2:35",
      what: "You read the changes and test the game",
      counts: true,
    },
    { when: "2:35–2:40", what: "You describe a bug you found", counts: true },
  ];

  const growth = [
    {
      title: "See your process",
      body: "Look back at where you got stuck and what got you moving again.",
    },
    {
      title: "Judged in context",
      body: "AI looks at the exchange and your timing, then gives a verdict with a reason. It can't invent hours.",
    },
    {
      title: "Checkable",
      body: "Reviewers see the reason behind the hours you submit, and a person makes the call.",
    },
  ];

  const privacy = [
    {
      title: "You choose",
      body: "Submit the projects you want. Keep the rest to yourself.",
    },
    {
      title: "Filtered first",
      body: "A filter on your computer removes common personal details and shows you the result. No filter catches everything.",
    },
    {
      title: "No training",
      body: "We won't train AI on your prompts or responses.",
    },
  ];

  const card =
    "rounded-3xl border border-white bg-surface/75 p-7 shadow-xl shadow-blue/10";
  const button =
    "inline-block rounded-full bg-primary px-7 py-3.5 font-semibold text-on-primary hover:opacity-90";
</script>

<svelte:head><title>{page_title}</title></svelte:head>

<div class="min-h-screen w-full text-surface-content">
  <div class="mx-auto max-w-[1040px] px-6">
    {#each flash as item}
      <div class="flash-message mt-4 {item.class_name}">{item.message}</div>
    {/each}

    <nav class="flex flex-wrap items-center justify-between gap-3 py-6">
      <span class="font-extrabold tracking-[0.3em]">VERUM</span>
      <div class="flex gap-6 text-secondary">
        <a href="#how">How it counts</a>
        <a href="#privacy">Privacy</a>
        <Link href={staticPages.signin.path()}>Sign in</Link>
      </div>
    </nav>

    <header class="pt-16 text-center">
      <span
        class="rounded-full border border-white bg-surface/60 px-4 py-1 text-sm"
      >
        Early version · open source (AGPLv3)
      </span>
      <h1
        class="my-6 text-[clamp(42px,8vw,84px)] font-extrabold leading-[1.05] tracking-tight"
      >
        Build with AI.<br />
        <span
          class="bg-linear-to-r from-blue to-cyan bg-clip-text text-transparent"
        >
          Keep your hours true.
        </span>
      </h1>
      <p class="mx-auto max-w-xl text-xl text-secondary">
        Verum is a time tracker designed to count the work you actually did, and
        show you why.
      </p>
      <div class="mt-8 flex flex-wrap justify-center gap-3">
        <a class={button} href="#how">See how it counts</a>
        <Link class={button} href={staticPages.signin.path()}>
          Sign in with Hack Club
        </Link>
      </div>
      <div class="horizon" aria-hidden="true">
        <div class="sun"></div>
        <div class="ring outer"></div>
        <div class="ring inner"></div>
      </div>
    </header>

    <section id="how" class="py-16">
      <h2 class="mb-2 text-3xl font-bold">Every minute has a reason</h2>
      <p class="mb-8 max-w-2xl text-secondary">
        An example of the timeline we're designing. The agent's solo work isn't
        yours. Reading, testing and steering it is.
      </p>
      <div class={card}>
        {#each timeline as row (row.when)}
          <div
            class="grid grid-cols-[1fr_auto] gap-3 border-b border-surface-200 py-3 last:border-0 md:grid-cols-[120px_1fr_110px]"
          >
            <span class="col-span-2 text-sm md:col-span-1 md:text-base"
              >{row.when}</span
            >
            <span>{row.what}</span>
            <b class="text-right {row.counts ? 'text-green' : 'text-muted'}">
              {row.counts ? "Counts" : "Not counted"}
            </b>
          </div>
        {/each}
      </div>
    </section>

    <section class="py-16">
      <h2 class="mb-8 text-3xl font-bold">Made for getting better</h2>
      <div class="grid gap-5 md:grid-cols-3">
        {#each growth as item (item.title)}
          <div class={card}>
            <h3 class="mb-2 font-bold">{item.title}</h3>
            <p class="text-secondary">{item.body}</p>
          </div>
        {/each}
      </div>
    </section>

    <section id="privacy" class="py-16">
      <h2 class="mb-2 text-3xl font-bold">You see it before it leaves</h2>
      <p class="mb-8 text-secondary">These are the rules we're building to.</p>
      <div class="grid gap-5 md:grid-cols-3">
        {#each privacy as item (item.title)}
          <div class={card}>
            <h3 class="mb-2 font-bold">{item.title}</h3>
            <p class="text-secondary">{item.body}</p>
          </div>
        {/each}
      </div>
    </section>

    <footer class="py-10 text-center text-sm text-secondary">
      Verum is Latin for "true".
      <a
        class="underline"
        href="https://github.com/Tacocat991763/verum/tree/verum-hackatime"
        >Source</a
      >, built on
      <a class="underline" href="https://github.com/hackclub/hackatime"
        >Hackatime</a
      >
      by Hack Club.
    </footer>
  </div>
</div>

<style>
  .horizon {
    position: relative;
    height: 220px;
    margin-top: 40px;
    overflow: hidden;
  }
  .sun,
  .ring {
    position: absolute;
    left: 50%;
    transform: translateX(-50%);
    border-radius: 50%;
  }
  .sun {
    top: 40px;
    width: 340px;
    height: 340px;
    background: linear-gradient(180deg, #ffb454, #ffe3b8 50%, transparent 70%);
  }
  .ring {
    height: 200px;
    border: 2px solid;
  }
  .outer {
    top: 110px;
    width: 820px;
    border-color: #3d6bff55;
  }
  .inner {
    top: 140px;
    width: 620px;
    border-color: #00a6a666;
  }
</style>
