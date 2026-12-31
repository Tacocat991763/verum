<script lang="ts">
  import type { Footer } from "../../types";
  import { sessions } from "../../api";

  let {
    footer,
    showStopImpersonating,
  }: {
    footer: Footer;
    showStopImpersonating: boolean;
  } = $props();

  const stopImpersonatingPath = sessions.stopImpersonating.path();
</script>

<footer
  class="relative w-full mt-12 mb-5 p-2.5 text-center text-xs text-text-muted"
>
  <div class="container mx-auto">
    <p class="brightness-60 hover:brightness-100 transition-all duration-200">
      Verum is <a
        href={footer.commit_link}
        class="text-inherit underline opacity-80 hover:opacity-100 transition-opacity duration-200"
        >open source</a
      >.
    </p>
    {#if showStopImpersonating}
      <a
        href={stopImpersonatingPath}
        class="text-primary font-bold hover:text-red transition-colors duration-200"
        >Stop impersonating</a
      >
    {/if}
  </div>
</footer>
