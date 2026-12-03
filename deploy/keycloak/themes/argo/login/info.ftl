<#-- Come il info.ftl base di Keycloak 26.8.2, ma dove il base rimanda alla console account
     (client.baseUrl) o non mette link (skipLink, es. "account aggiornato"
     a fine invito) mostra il bottone verso il portale delle app. -->
<#import "template.ftl" as layout>
<@layout.registrationLayout displayMessage=false; section>
    <#if section = "header">
        <#if messageHeader??>
            ${kcSanitize(msg("${messageHeader}"))?no_esc}
        <#else>
            ${message.summary}
        </#if>
    <#elseif section = "form">
    <div id="kc-info-message">
        <p class="instruction">${message.summary}<#if requiredActions??><#list requiredActions>: <b><#items as reqActionItem>${kcSanitize(msg("requiredAction.${reqActionItem}"))?no_esc}<#sep>, </#items></b></#list><#else></#if></p>
        <#if skipLink??>
            <#-- Fine dell'invito: Keycloak qui non mostra link, Argo porta al portale. -->
            <#if (properties.argoAppsUrl)?has_content>
                <a class="${properties.kcButtonClass!} ${properties.kcButtonPrimaryClass!} ${properties.kcButtonBlockClass!}" href="${properties.argoAppsUrl}">${msg("argoExploreApps")}</a>
            </#if>
        <#else>
            <#if pageRedirectUri?has_content>
                <p><a href="${pageRedirectUri}">${msg("backToApplication")}</a></p>
            <#elseif actionUri?has_content>
                <p><a href="${actionUri}">${msg("proceedWithAction")}</a></p>
            <#elseif (properties.argoAppsUrl)?has_content>
                <a class="${properties.kcButtonClass!} ${properties.kcButtonPrimaryClass!} ${properties.kcButtonBlockClass!}" href="${properties.argoAppsUrl}">${msg("argoExploreApps")}</a>
            </#if>
        </#if>
    </div>
    </#if>
</@layout.registrationLayout>
