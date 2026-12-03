<#-- Benvenuto: il listener "email" la manda quando l'utente registra una passkey
     (KC_SPI_EVENTS_LISTENER__EMAIL__INCLUDE_EVENTS=UPDATE_CREDENTIAL). -->
<#import "template.ftl" as layout>
<@layout.emailLayout>
${kcSanitize(msg("argoWelcomeBodyHtml", properties.argoAppsUrl))?no_esc}
</@layout.emailLayout>
