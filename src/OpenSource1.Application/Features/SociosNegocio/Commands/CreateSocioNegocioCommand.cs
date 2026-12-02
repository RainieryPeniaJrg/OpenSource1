/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.SociosNegocio.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.SociosNegocio.Commands;

/// <summary>
/// Alta de socio de negocio. Los grupos contables (Task 5.3) son opcionales: <see langword="null"/> = el grupo semilla por defecto
/// (NACIONAL / ITBIS18 / GENERAL; queda null si esa semilla fue borrada). Si vienen, deben existir (400
/// <c>socio_negocio.grupo_invalido</c>).
/// </summary>
public sealed record CreateSocioNegocioCommand(
    string NombreComercial,
    string? RazonSocial,
    TipoSocioNegocio Tipo,
    TipoDocumentoFiscal TipoDocumentoFiscal,
    string? NumeroDocumentoFiscal,
    string? Email,
    string? Telefono,
    string? DireccionLinea1,
    string? DireccionLinea2,
    string? Ciudad,
    string? Sector,
    string? PaisCodigo,
    Guid? TerminoPagoId,
    decimal LimiteCredito,
    BloqueoSocioNegocio Bloqueado,
    string? ImagePath = null,
    Guid? GrupoNegocioId = null,
    Guid? GrupoIvaNegocioId = null,
    Guid? GrupoClienteContableId = null) : IRequest<Result<SocioNegocioResponse>>, IDatosSocioNegocio;
