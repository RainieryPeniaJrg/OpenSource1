/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;

namespace OpenSource1.SmokeTests.TestInfrastructure;

/// <summary>
/// HTML de páginas SSR listo para afirmar texto visible: Razor codifica los acentos (<c>&amp;#xE1;</c>…), así que las
/// aserciones se hacen siempre sobre el HTML decodificado. Helper único: no copiar <c>HtmlAsync</c> en cada test.
/// </summary>
public static class HtmlSsr
{
    /// <summary>GET de <paramref name="url"/>; exige 200 y devuelve el cuerpo decodificado.</summary>
    public static async Task<string> HtmlAsync(HttpClient cliente, string url)
    {
        var respuesta = await cliente.GetAsync(url);
        var html = await respuesta.Content.ReadAsStringAsync();
        Assert.True(respuesta.StatusCode == HttpStatusCode.OK, $"GET {url} devolvió {respuesta.StatusCode}: {html}");
        return Decodificar(html);
    }

    /// <summary>Decodifica entidades HTML (<see cref="WebUtility.HtmlDecode(string?)"/>).</summary>
    public static string Decodificar(string html) => WebUtility.HtmlDecode(html);
}
