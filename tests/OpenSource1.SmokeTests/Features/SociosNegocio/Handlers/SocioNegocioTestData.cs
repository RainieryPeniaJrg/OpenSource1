/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.SociosNegocio.Commands;
using OpenSource1.Core.Enums;

namespace OpenSource1.SmokeTests.Features.SociosNegocio.Handlers;

internal static class SocioNegocioTestData
{
    public static CreateSocioNegocioCommand Create(
        string nombreComercial = "Comercial SRL",
        TipoSocioNegocio tipo = TipoSocioNegocio.Cliente,
        TipoDocumentoFiscal tipoDocumento = TipoDocumentoFiscal.SinDocumento,
        string? numeroDocumento = null,
        string? email = null,
        decimal limiteCredito = 0m,
        Guid? terminoPagoId = null,
        BloqueoSocioNegocio bloqueado = BloqueoSocioNegocio.Ninguno,
        string? paisCodigo = null,
        string? direccionLinea1 = null,
        string? direccionLinea2 = null) => new(
            nombreComercial, null, tipo, tipoDocumento, numeroDocumento, email, null,
            direccionLinea1, direccionLinea2, null, null, paisCodigo, terminoPagoId, limiteCredito, bloqueado);

    /// <summary>Comando de modificación; todo lo que no se pasa queda en null (= conservar).</summary>
    public static UpdateSocioNegocioCommand Update(
        Guid id,
        string nombreComercial = "Comercial SRL",
        TipoSocioNegocio? tipo = null,
        TipoDocumentoFiscal? tipoDocumento = null,
        string? numeroDocumento = null,
        string? email = null,
        decimal? limiteCredito = null,
        Guid? terminoPagoId = null,
        BloqueoSocioNegocio? bloqueado = null,
        string? razonSocial = null,
        string? ciudad = null) => new(
            id, nombreComercial, razonSocial, tipo, tipoDocumento, numeroDocumento, email, null,
            null, null, ciudad, null, null, terminoPagoId, limiteCredito, bloqueado);
}
