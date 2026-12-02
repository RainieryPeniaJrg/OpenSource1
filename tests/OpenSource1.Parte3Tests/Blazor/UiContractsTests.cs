/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Text.Json;
using System.Text.RegularExpressions;

namespace OpenSource1.Parte3Tests.Frontend;

public sealed class UiContractsTests
{
    private static string Root
    {
        get
        {
            var path = new DirectoryInfo(AppContext.BaseDirectory);
            while (path is not null && !File.Exists(Path.Combine(path.FullName, "test.slnx"))) path = path.Parent;
            return path?.FullName ?? throw new InvalidOperationException("source_root_required");
        }
    }

    [Fact]
    public void Matriz_ContieneCadaRutaOriginalYNuevaSinDuplicadosNiFamiliasVacias()
    {
        using var baseline = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root, "docs/superpowers/analysis/2026-11-12-parte3-inventario.json")));
        using var matrix = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root, "docs/entregable-parte-3/matriz-ui.json")));
        var expected = baseline.RootElement.GetProperty("pages").EnumerateArray().SelectMany(p =>
            p.GetProperty("routes").EnumerateArray().Select(r => (File: p.GetProperty("file").GetString(), Route: r.GetString()))).ToHashSet();
        var rows = matrix.RootElement.GetProperty("routes").EnumerateArray().ToArray();
        var actual = rows.Select(r => (File: r.GetProperty("file").GetString(), Route: r.GetProperty("route").GetString())).ToHashSet();
        Assert.Equal(84, expected.Count);
        Assert.Equal(rows.Length, actual.Count);
        Assert.True(expected.IsSubsetOf(actual));
        Assert.Contains(actual, x => x.Route == "/integraciones/mensajeria");
        Assert.All(rows, row =>
        {
            Assert.False(string.IsNullOrWhiteSpace(row.GetProperty("family").GetString()));
            Assert.False(string.IsNullOrWhiteSpace(row.GetProperty("reason").GetString()));
            Assert.Equal(JsonValueKind.Array, row.GetProperty("scenario").ValueKind);
            Assert.Equal(JsonValueKind.Array, row.GetProperty("evidence").ValueKind);
        });
    }

    [Fact]
    public void Matriz_NoOmiteRutasConBomUtf8EnPaginasAuxiliares()
    {
        using var matrix = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root, "docs/entregable-parte-3/matriz-ui.json")));
        var routes = matrix.RootElement.GetProperty("routes").EnumerateArray().Select(r => r.GetProperty("route").GetString()).ToHashSet();
        Assert.Contains("/Error", routes);
        Assert.Contains("/not-found", routes);
    }

    [Fact]
    public void CabecerasDeTabla_DeclaranScopeColEnTodasLasFamilias()
    {
        var missing = new List<string>();
        foreach (var file in Directory.EnumerateFiles(Path.Combine(Root, "src/OpenSource1.Blazor/Components"), "*.razor", SearchOption.AllDirectories))
        foreach (Match head in Regex.Matches(File.ReadAllText(file), @"<thead\b[\s\S]*?</thead>"))
        foreach (Match cell in Regex.Matches(head.Value, @"<th\b[^>]*>"))
            if (!Regex.IsMatch(cell.Value, "\\bscope=\"col\"")) missing.Add(Path.GetRelativePath(Root, file));
        Assert.True(missing.Count == 0, "Missing scope=col: " + string.Join(", ", missing.Distinct()));
    }

    [Fact]
    public void Paginas_ConservanStaticSsrSinDirectivasInteractivas()
    {
        var interactive = Directory.EnumerateFiles(Path.Combine(Root, "src/OpenSource1.Blazor/Components"), "*.razor", SearchOption.AllDirectories)
            .Where(file => Regex.IsMatch(File.ReadAllText(file), @"^\s*@rendermode\b", RegexOptions.Multiline)).ToArray();
        Assert.Empty(interactive);
    }
}
