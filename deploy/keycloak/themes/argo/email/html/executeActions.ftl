<#-- Invito: registra la passkey. Testi in messages_*.properties (argoInvite*). -->
<#import "template.ftl" as layout>
<@layout.emailLayout>
<@layout.title msg("argoInviteTitle")/>
<@layout.para msg("argoInviteIntro")/>
<@layout.button link msg("argoInviteButton")/>
<@layout.para msg("argoInviteHint", linkExpirationFormatter(linkExpiration))/>
<@layout.note msg("argoInviteNotYou")/>
</@layout.emailLayout>
