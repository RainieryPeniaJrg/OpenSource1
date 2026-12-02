/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Text.Json;
namespace OpenSource1.Parte3Tests.Frontend;

public sealed class LocalAssetsTests
{
    private static string Root
    {
        get
        {
            var p = new DirectoryInfo(AppContext.BaseDirectory);
            while (p is not null && !File.Exists(Path.Combine(p.FullName,"test.slnx"))) p=p.Parent;
            return p?.FullName ?? throw new InvalidOperationException("source_root_required");
        }
    }
    [Fact]
    public void Html_SinCdnNiFuentesExternas_AssetsLocalesConFingerprint()
    {
        var html=File.ReadAllText(Path.Combine(Root,"src/OpenSource1.Blazor/Components/App.razor"));
        Assert.DoesNotContain("https://cdn.",html);
        Assert.DoesNotContain("fonts.googleapis.com",html);
        Assert.DoesNotContain("fonts.gstatic.com",html);
        Assert.DoesNotContain("tailwind.config",html);
        Assert.Contains("Assets[\"ui.css\"]",html);
        Assert.Contains("Assets[\"vendor/chart.umd.js\"]",html);
    }
    [Fact]
    public void EstilosYFuentes_ConservanInterAzulYEstadosOscuros()
    {
        var root=Path.Combine(Root,"src/OpenSource1.Blazor/wwwroot");
        var css=File.ReadAllText(Path.Combine(root,"ui.css"));
        Assert.Contains("font-family:Inter",css);
        Assert.Contains("--ax-color-brand: #2155d9",css);
        Assert.Contains(".bg-brand-600",css);
        Assert.Contains(".dark\\:text-slate-100",css);
        foreach(var weight in new[]{400,500,600,700,800})
            Assert.True(File.Exists(Path.Combine(root,$"vendor/fonts/inter-latin-{weight}-normal.woff2")));
        Assert.True(new FileInfo(Path.Combine(root,"vendor/chart.umd.js")).Length>10000);
        foreach(var license in new[]{"Inter-OFL.txt","Chartjs-MIT.txt","Tailwind-MIT.txt"})
            Assert.False(string.IsNullOrWhiteSpace(File.ReadAllText(Path.Combine(root,"vendor/licenses",license))));
    }
    [Fact]
    public void DependenciasExactas_YDockerReconstruyeSinNodeModulesDelHost()
    {
        using var package=JsonDocument.Parse(File.ReadAllText(Path.Combine(Root,"src/OpenSource1.Blazor/package.json")));
        var deps=package.RootElement.GetProperty("devDependencies");
        Assert.Equal("3.4.19",deps.GetProperty("tailwindcss").GetString());
        Assert.Equal("4.6.1",deps.GetProperty("chart.js").GetString());
        Assert.Equal("5.3.0",deps.GetProperty("@fontsource/inter").GetString());
        Assert.True(File.Exists(Path.Combine(Root,"src/OpenSource1.Blazor/package-lock.json")));
        var docker=File.ReadAllText(Path.Combine(Root,"Dockerfile.blazor"));
        Assert.Contains("npm ci --ignore-scripts",docker);
        Assert.Contains("COPY --from=assets",docker);
    }
}
