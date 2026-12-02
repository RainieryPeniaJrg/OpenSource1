/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Common;

namespace OpenSource1.SmokeTests.Core.Common;

public class PageRequestTests
{
    [Fact]
    public void Normalizar_CorrigePaginaMenorQueUno()
    {
        Assert.Equal(1, new PageRequest(0, 50).Normalizar().Pagina);
        Assert.Equal(1, new PageRequest(-5, 50).Normalizar().Pagina);
    }

    [Fact]
    public void Normalizar_LimitaElTamanoMaximo()
    {
        Assert.Equal(PageRequest.TamanoMaximo, new PageRequest(1, 5_000).Normalizar().TamanoPagina);
    }

    [Fact]
    public void Normalizar_CorrigeTamanoMenorQueUno()
    {
        Assert.Equal(PageRequest.TamanoPorDefecto, new PageRequest(1, 0).Normalizar().TamanoPagina);
    }

    [Fact]
    public void Offset_SeCalculaDesdeLaPaginaNormalizada()
    {
        Assert.Equal(0, new PageRequest(1, 20).Normalizar().Offset);
        Assert.Equal(40, new PageRequest(3, 20).Normalizar().Offset);
    }

    [Fact]
    public void Offset_PaginaEnorme_SeAcotaAIntMaxValueSinDesbordar()
    {
        Assert.Equal(int.MaxValue, new PageRequest(int.MaxValue, 50).Normalizar().Offset);
        Assert.Equal(int.MaxValue, new PageRequest(int.MaxValue, PageRequest.TamanoMaximo).Normalizar().Offset);
        // Justo en el límite: (2 - 1) * int.MaxValue no se acota.
        Assert.Equal(int.MaxValue, new PageRequest(2, int.MaxValue).Offset);
    }

    [Fact]
    public void Offset_SinNormalizar_NuncaEsNegativo()
    {
        Assert.Equal(0, new PageRequest(0, 50).Offset);
        Assert.Equal(0, new PageRequest(3, -20).Offset);
    }

    [Fact]
    public void TotalPaginas_RedondeaHaciaArriba()
    {
        var pagina = new PagedResult<int>([1, 2], 1, 20, 41);
        Assert.Equal(3, pagina.TotalPaginas);
    }

    [Fact]
    public void TotalPaginas_ConCeroElementos_EsCero()
    {
        Assert.Equal(0, new PagedResult<int>([], 1, 20, 0).TotalPaginas);
    }

    [Fact]
    public void Vacio_CreaResultadoVacioConservandoPaginacion()
    {
        var peticion = new PageRequest(3, 25);
        var resultado = PagedResult<string>.Vacio(peticion);

        Assert.Empty(resultado.Items);
        Assert.Equal(0, resultado.Total);
        Assert.Equal(3, resultado.Pagina);
        Assert.Equal(25, resultado.TamanoPagina);
    }
}
