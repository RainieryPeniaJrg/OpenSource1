/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Globalization;
using System.Net;
using System.Reflection;
using System.Text.RegularExpressions;
using Dapper;
using Moq;
using OpenSource1.AmpliacionTests.TestInfrastructure;
using OpenSource1.Application.Data;
using OpenSource1.Application.Features.Productos;
using OpenSource1.Core.Common;
using OpenSource1.Infrastructure.Data.Queries;

namespace OpenSource1.AmpliacionTests;

[Collection("AmpliacionSerial")]
public sealed class ClienteNumericFilterContractTests
{
    // Regression: advertising an operator prefix breaks the real invariant numeric parser.
    [Theory]
    [InlineData("precioVenta", "PrecioVenta", "AddExactFilter", "=")]
    [InlineData("existencia", "Existencia", "AddMinimumFilter", ">=")]
    public async Task RenderedExamplesSatisfyRealNumericParserAndComparison(
        string input, string column, string method, string comparison)
    {
        var html = await RenderCatalog();
        var placeholder = Attribute(Input(html, input), "placeholder");
        Assert.StartsWith("Ej.: ", placeholder);
        var example = placeholder[5..];
        Assert.Matches(@"^[0-9]+(?:\.[0-9]+)?$", example);

        var (result, clauses, parameters) = ParseNumeric(method, column, example);
        Assert.True(result.EsExito);
        Assert.Empty(result.Errores);
        Assert.Equal($"\"{column}\" {comparison} @{column}Val0", Assert.Single(clauses));
        Assert.Equal(column + "Val0", Assert.Single(parameters.ParameterNames));
        // Literal decimal/zero expectations, not a parser-derived expected value.
        Assert.Equal(column == "PrecioVenta" ? 10.50m : 0m, parameters.Get<decimal>(column + "Val0"));
    }

    // Regression: missing/unassociated guidance leaves exact/minimum and invariant format ambiguous.
    [Theory]
    [InlineData("precioVenta", "precio exacto")]
    [InlineData("existencia", "existencia mínima")]
    public async Task RenderedHelpAssociatesNumericSemanticsAndInvariantFormat(string input, string semantics)
    {
        var html = await RenderCatalog();
        var describedBy = Attribute(Input(html, input), "aria-describedby");
        Assert.False(string.IsNullOrWhiteSpace(describedBy));
        var help = string.Join(" ", describedBy.Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(id =>
        {
            var match = Regex.Match(html, "<p\\b[^>]*id=\"" + Regex.Escape(id) + "\"[^>]*>(.*?)</p>", RegexOptions.Singleline);
            Assert.True(match.Success, "Numeric help must reference a rendered explanation.");
            return WebUtility.HtmlDecode(match.Groups[1].Value);
        }));
        Assert.Contains(semantics, help, StringComparison.OrdinalIgnoreCase);
        if (input == "existencia") Assert.Contains("mayor o igual", help, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("punto decimal", help, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("sin separadores de miles", help, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("ni prefijos de comparación", help, StringComparison.OrdinalIgnoreCase);
    }

    // Characterization, not new product RED: both actual repository call sites reject these terms.
    [Theory]
    [InlineData("PrecioVenta", "AddExactFilter", ">10")]
    [InlineData("Existencia", "AddMinimumFilter", ">0")]
    [InlineData("Existencia", "AddMinimumFilter", "<5")]
    public async Task HistoricalOperatorTermsAreRejectedByRealHelperAndRepository(
        string column, string method, string term)
    {
        var (result, clauses, parameters) = ParseNumeric(method, column, term);
        Assert.True(result.EsFallo);
        Assert.Equal("filtro.valor_invalido", Assert.Single(result.Errores).Codigo);
        Assert.Empty(clauses);
        Assert.Empty(parameters.ParameterNames);

        var session = new Mock<IDbSession>(MockBehavior.Strict);
        var repository = new DapperProductoReadRepository(session.Object);
        var criteria = new ProductoSearchCriteria(null, null, null, null, null, null,
            column == "PrecioVenta" ? term : null, column == "Existencia" ? term : null);
        var actual = await repository.ListAsync(criteria, new PageRequest());
        Assert.True(actual.EsFallo);
        Assert.Equal("filtro.valor_invalido", Assert.Single(actual.Errores).Codigo);
        session.VerifyNoOtherCalls(); // Invalid filters fail before opening/querying any database.
    }

    private static async Task<string> RenderCatalog()
    {
        using var factory = new ClienteFactory();
        var (client, login) = await factory.Login();
        using (client)
        using (login)
        {
            Assert.Equal(HttpStatusCode.Redirect, login.StatusCode);
            Assert.Equal(1, factory.LoginCalls);
            using var response = await client.GetAsync("/cliente/");
            Assert.Equal(HttpStatusCode.OK, response.StatusCode);
            Assert.Equal(1, factory.MeCalls);
            Assert.Equal(1, factory.ProductCalls);
            // Test upstream only enables the real Razor page; its 200 is NOT numeric acceptance.
            return await response.Content.ReadAsStringAsync();
        }
    }

    private static string Input(string html, string id)
    {
        var match = Regex.Match(html, "<input\\b[^>]*id=\"" + Regex.Escape(id) + "\"[^>]*>");
        Assert.True(match.Success, "Expected numeric input on the rendered catalog.");
        Assert.Equal(id, Attribute(match.Value, "name"));
        return match.Value;
    }

    private static string Attribute(string tag, string name)
    {
        var match = Regex.Match(tag, "\\s" + Regex.Escape(name) + "=\"([^\"]*)\"");
        Assert.True(match.Success, "Expected numeric input attribute: " + name);
        return WebUtility.HtmlDecode(match.Groups[1].Value);
    }

    private static (Result Result, List<string> Clauses, DynamicParameters Parameters) ParseNumeric(
        string method, string column, string value)
    {
        var assembly = typeof(DapperProductoReadRepository).Assembly;
        var builder = assembly.GetType("OpenSource1.Infrastructure.Data.Queries.FilterExpressionBuilder", throwOnError: true)!;
        var permitted = typeof(DapperProductoReadRepository).GetField("ColumnasPermitidas", BindingFlags.Static | BindingFlags.NonPublic)!.GetValue(null);
        var parser = builder.GetMethod(method, BindingFlags.Public | BindingFlags.Static)!.MakeGenericMethod(typeof(decimal));
        var clauses = new List<string>();
        var parameters = new DynamicParameters();
        // The repository's existing decimal contract; invoke the ACTUAL helper, never a copy/stub.
        Func<string, (bool Ok, decimal Value)> tryParse = term =>
            (decimal.TryParse(term, NumberStyles.Any, CultureInfo.InvariantCulture, out var number), number);
        var result = (Result)parser.Invoke(null, [clauses, parameters, permitted, column, value, tryParse])!;
        return (result, clauses, parameters);
    }
}
