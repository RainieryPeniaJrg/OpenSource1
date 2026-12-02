/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Infrastructure.Data.Queries;

namespace OpenSource1.SmokeTests.Infrastructure.Queries;

public class FilterExpressionBuilderTests
{
    private static readonly ColumnasPermitidas Permitidas = new("Nombre", "Precio");

    [Fact]
    public void AddTextFilter_ColumnaNoPermitida_Lanza()
    {
        var filtros = new List<string>();
        var parametros = new DynamicParameters();

        Assert.Throws<ArgumentException>(() =>
            FilterExpressionBuilder.AddTextFilter(filtros, parametros, Permitidas, "Inyeccion", "x"));
    }

    [Fact]
    public void AddExactFilter_ValorInvalido_DevuelveFallo()
    {
        var filtros = new List<string>();
        var parametros = new DynamicParameters();

        var resultado = FilterExpressionBuilder.AddExactFilter<decimal>(
            filtros, parametros, Permitidas, "Precio", "abc",
            t => (decimal.TryParse(t, out var v), v));

        Assert.False(resultado.EsExito);
        Assert.Equal("filtro.valor_invalido", resultado.Errores[0].Codigo);
        Assert.Empty(filtros);
    }

    [Fact]
    public void AddExactFilter_ValorValido_AgregaClausula()
    {
        var filtros = new List<string>();
        var parametros = new DynamicParameters();

        var resultado = FilterExpressionBuilder.AddExactFilter<decimal>(
            filtros, parametros, Permitidas, "Precio", "10.50",
            t => (decimal.TryParse(t, System.Globalization.CultureInfo.InvariantCulture, out var v), v));

        Assert.True(resultado.EsExito);
        Assert.Single(filtros);
    }

    [Fact]
    public void AddTextFilter_ColumnaMaliciosa_NuncaLlegaAlSqlGenerado()
    {
        // Evidencia a nivel del builder (no solo de ColumnasPermitidas.Citar): un nombre
        // de columna hostil no debe producir cláusula SQL alguna ni aparecer en ella.
        const string columnaMaliciosa = "Nombre\"; DROP TABLE \"SociosNegocio";
        var filtros = new List<string>();
        var parametros = new DynamicParameters();

        var excepcion = Assert.Throws<ArgumentException>(() =>
            FilterExpressionBuilder.AddTextFilter(filtros, parametros, Permitidas, columnaMaliciosa, "x"));

        Assert.Empty(filtros);
        Assert.DoesNotContain("DROP TABLE", excepcion.Message.Replace(columnaMaliciosa, string.Empty));
    }

    [Fact]
    public void AddTextFilter_TerminoConPorcentaje_EscapaElMetacaracterEnElParametroYUsaEscapeEnElSql()
    {
        // Hallazgo 8: un usuario que busca literalmente "50%" no debe obtener el "%" interpretado
        // como comodín de LIKE/ILIKE.
        var filtros = new List<string>();
        var parametros = new DynamicParameters();

        FilterExpressionBuilder.AddTextFilter(filtros, parametros, Permitidas, "Nombre", "50%");

        Assert.Single(filtros);
        Assert.Contains("ESCAPE '\\'", filtros[0]);

        var nombreParametro = Assert.Single(parametros.ParameterNames);
        var valor = parametros.Get<string>(nombreParametro);
        Assert.Equal("%50\\%%", valor);
    }

    [Fact]
    public void AddTextFilter_TerminoConGuionBajoYBackslash_EscapaAmbos()
    {
        var filtros = new List<string>();
        var parametros = new DynamicParameters();

        FilterExpressionBuilder.AddTextFilter(filtros, parametros, Permitidas, "Nombre", "a_b\\c");

        var nombreParametro = Assert.Single(parametros.ParameterNames);
        var valor = parametros.Get<string>(nombreParametro);
        Assert.Equal("%a\\_b\\\\c%", valor);
    }

    [Fact]
    public void AddTextFilter_TerminoConAsteriscoYPorcentajeLiteral_EscapaSoloElLiteral()
    {
        // El "*" sigue funcionando como comodín de nuestra sintaxis de glob (-> "%"); el "%"
        // literal del término del usuario se escapa independientemente de eso.
        var filtros = new List<string>();
        var parametros = new DynamicParameters();

        FilterExpressionBuilder.AddTextFilter(filtros, parametros, Permitidas, "Nombre", "*50%*");

        var nombreParametro = Assert.Single(parametros.ParameterNames);
        var valor = parametros.Get<string>(nombreParametro);
        Assert.Equal("%50\\%%", valor);
    }

    [Fact]
    public void AddExactFilter_ColumnaMaliciosa_NuncaLlegaAlSqlGenerado()
    {
        const string columnaMaliciosa = "Precio\"; DROP TABLE \"Productos";
        var filtros = new List<string>();
        var parametros = new DynamicParameters();

        Assert.Throws<ArgumentException>(() =>
            FilterExpressionBuilder.AddExactFilter<decimal>(
                filtros, parametros, Permitidas, columnaMaliciosa, "1",
                t => (decimal.TryParse(t, out var v), v)));

        Assert.Empty(filtros);
    }
}
