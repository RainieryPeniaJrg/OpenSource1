/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias BlazorApp;
using System.Net;
using System.Security.Claims;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Components;
using Microsoft.AspNetCore.Components.Authorization;
using Microsoft.AspNetCore.Components.Web;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Moq;
using BlazorApp::OpenSource1.Blazor.Components.Layout;
using BlazorApp::OpenSource1.Blazor.Navigation;

namespace OpenSource1.Parte3Tests.Frontend;

public sealed class SkipLinkCompatibilityTests
{
    [Theory]
    [InlineData("/facturas-venta/nueva", "?socioId=abc", "?socioId=abc")]
    [InlineData("/facturas-venta", "?socioId=abc", "?socioId=abc")]
    [InlineData("/unidades-medida", "?sel=abc", "")]
    [InlineData("/almacenes", "?sel=abc", "")]
    [InlineData("/unidades-medida", "?sel=abc&codigo=K&pagina=2&returnUrl=%2Fproductos", "?codigo=K&pagina=2&returnUrl=%2Fproductos")]
    [InlineData("/almacenes", "?sel=7a000000-0000-0000-0000-000000000001&codigo=K&returnUrl=%2Fproductos", "?sel=7a000000-0000-0000-0000-000000000001&codigo=K&returnUrl=%2Fproductos")]
    [InlineData("/almacenes", "?sel=abc&sel=7a000000-0000-0000-0000-000000000001&returnUrl=https%3A%2F%2Fevil.example", "?sel=7a000000-0000-0000-0000-000000000001&returnUrl=%2F")]
    public async Task DocumentoActual_IgnoraSeleccionIlegible_ConservaFiltrosSeleccionValidaYRetornoSeguro(string path, string query, string expectedQuery)
    {
        var context = new DefaultHttpContext();
        context.Request.Scheme = "https";
        context.Request.Host = new HostString("axion.example.test");
        context.Request.PathBase = "/erp";
        context.Request.Path = path;
        context.Request.QueryString = new QueryString(query);
        var current = "https://axion.example.test/erp" + path + query;
        var registry = new Mock<IRegistroModulos>();
        registry.SetupGet(x => x.Grupos).Returns(Array.Empty<GrupoModulo>());
        registry.Setup(x => x.VisiblesAsync(It.IsAny<ClaimsPrincipal>())).ReturnsAsync(Array.Empty<Modulo>());
        var services = new ServiceCollection().AddLogging();
        services.AddAuthorizationCore();
        services.AddSingleton<IHttpContextAccessor>(new HttpContextAccessor { HttpContext = context });
        services.AddSingleton<NavigationManager>(new DocumentNavigation(current));
        services.AddSingleton(registry.Object);
        services.AddSingleton(Mock.Of<IErrorBoundaryLogger>());
        using var provider = services.BuildServiceProvider();
        await using var renderer = new HtmlRenderer(provider, provider.GetRequiredService<ILoggerFactory>());
        var html = await renderer.Dispatcher.InvokeAsync(async () =>
        {
            RenderFragment child = b =>
            {
                b.OpenComponent<MainLayout>(0);
                b.AddAttribute(1, "Body", (RenderFragment)(body => body.AddMarkupContent(0, "<input id=\"unsaved\" value=\"retain\" />")));
                b.CloseComponent();
            };
            var state = Task.FromResult(new AuthenticationState(new ClaimsPrincipal(new ClaimsIdentity())));
            var result = await renderer.RenderComponentAsync<CascadingValue<Task<AuthenticationState>>>(ParameterView.FromDictionary(new Dictionary<string, object?>
            {
                ["Value"] = state, ["IsFixed"] = true, ["ChildContent"] = child
            }));
            return WebUtility.HtmlDecode(result.ToHtmlString());
        });
        // Any href (relative OR absolute) must omit an ignored master selector.
        // This is the exact frozen regex that the former test failed to cover.
        Assert.DoesNotMatch("href=\"[^\"]*sel=abc", html);
        Assert.DoesNotMatch("href=\"/[^\"]*socioId=abc", html);
        var match = Regex.Match(html, "<a href=\"([^\"]+)\" class=\"ax-skip-link\"");
        Assert.True(match.Success);
        var target = new Uri(new Uri("https://axion.example.test/erp/"), match.Groups[1].Value);
        Assert.Equal("https://axion.example.test/erp" + path + expectedQuery + "#main-content", target.AbsoluteUri);
        Assert.Contains("id=\"main-content\"", html);
        Assert.Contains("value=\"retain\"", html);
    }

    private sealed class DocumentNavigation : NavigationManager
    {
        public DocumentNavigation(string uri) => Initialize("https://axion.example.test/erp/", uri);
        protected override void NavigateToCore(string uri, bool forceLoad) => throw new NotSupportedException();
    }
}
