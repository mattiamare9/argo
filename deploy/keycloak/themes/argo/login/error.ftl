<#-- Come l'error.ftl base di Keycloak 26.8.2, ma con "cookie non trovato" (pagina di login
     riaperta dopo la chiusura del browser) il link è marcato e argo.js torna all'app da solo;
     se il client non ha baseUrl il link porta al portale delle app. -->
<#import "template.ftl" as layout>
<@layout.registrationLayout displayMessage=false; section>
    <#if section = "header">
        ${kcSanitize(msg("errorTitle"))?no_esc}
    <#elseif section = "form">
        <div id="kc-error-message">
            <p class="instruction">${kcSanitize(message.summary)?no_esc}</p>
            <#if traceId??>
                <p class="instruction" id="traceId">${msg("traceIdSupportMessage", traceId)}</p>
            </#if>
            <#if skipLink??>
            <#else>
                <#if client?? && client.baseUrl?has_content>
                    <p><a id="backToApplication" href="${client.baseUrl}"<#if message.summary == msg("cookieNotFoundMessage")> data-argo-auto</#if>>${msg("backToApplication")}</a></p>
                <#elseif message.summary == msg("cookieNotFoundMessage") && (properties.argoAppsUrl)?has_content>
                    <#-- I client delle app non hanno baseUrl: si riparte dal portale. -->
                    <p><a id="backToApplication" href="${properties.argoAppsUrl}" data-argo-auto>${msg("backToApplication")}</a></p>
                </#if>
            </#if>
        </div>
    </#if>
</@layout.registrationLayout>
