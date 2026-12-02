/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias BlazorApp;
using BlazorApp::OpenSource1.Blazor.Components;

namespace OpenSource1.SmokeTests.Blazor;

public sealed class EntradaFechaTests
{
    [Theory]
    [InlineData("2026-09-25", 2026, 9, 25)]
    [InlineData("2000-01-01", 2000, 1, 1)]
    [InlineData("2026-12-31", 2026, 12, 31)]
    public void TryParse_AceptaElFormatoIsoDeUnInputDate(string texto, int anio, int mes, int dia)
    {
        Assert.True(EntradaFecha.TryParse(texto, out var valor, out var error), error);
        Assert.Equal(new DateOnly(anio, mes, dia), valor);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    public void TryParse_VacioOEspacios_NoEsError_YDevuelveFalseSinValor(string? texto)
    {
        Assert.False(EntradaFecha.TryParse(texto, out var valor, out var error));
        Assert.Null(error);
        Assert.Equal(default, valor);
    }

    [Theory]
    [InlineData("25/09/2026")]
    [InlineData("09-25-2026")]
    [InlineData("2026/09/25")]
    [InlineData("abc")]
    [InlineData("2026-13-01")]
    [InlineData("2026-09-32")]
    public void TryParse_FormatoDistintoAIso_SeRechazaConMensaje(string texto)
    {
        Assert.False(EntradaFecha.TryParse(texto, out _, out var error));
        Assert.NotNull(error);
    }

    [Fact]
    public void TryParse_ConEtiqueta_UsaElSujetoIndicadoEnElMensaje()
    {
        Assert.False(EntradaFecha.TryParse("no-es-fecha", out _, out var error, "La fecha de registro"));
        Assert.StartsWith("La fecha de registro", error);
    }

    [Fact]
    public void Formatear_ProduceElFormatoIsoQueEsperaUnInputDate()
    {
        Assert.Equal("2026-09-25", EntradaFecha.Formatear(new DateOnly(2026, 9, 25)));
    }

    [Fact]
    public void Formatear_Nullable_VacioCuandoNoHayValor()
    {
        Assert.Equal(string.Empty, EntradaFecha.Formatear((DateOnly?)null));
        Assert.Equal("2026-01-01", EntradaFecha.Formatear((DateOnly?)new DateOnly(2026, 1, 1)));
    }
}
