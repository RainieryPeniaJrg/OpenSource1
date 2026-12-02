/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.Series.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Series.Commands;

public sealed record CreateSerieCommand(string Codigo, string Descripcion, TipoDocumentoSerie TipoDocumento, bool PermiteHuecos, bool Activa)
    : IRequest<Result<SerieResponse>>;

public sealed record UpdateSerieCommand(
    Guid Id, string Codigo, string Descripcion, TipoDocumentoSerie TipoDocumento, bool PermiteHuecos, bool Activa, long Xmin)
    : IRequest<Result<SerieResponse>>;

/// <summary>Borrado lógico con el <c>xmin</c> que vio el usuario (obsoleto -&gt; 409).</summary>
public sealed record DeleteSerieCommand(Guid Id, long Xmin) : IRequest<Result>;

public sealed record CreateLineaSerieCommand(
    Guid SerieId, string NumeroInicial, string NumeroFinal, string? NumeroAviso, string? UltimoNumeroUsado, DateOnly FechaInicial,
    int Incremento, bool Bloqueada) : IRequest<Result<LineaSerieResponse>>;

public sealed record UpdateLineaSerieCommand(
    Guid SerieId, Guid Id, string NumeroInicial, string NumeroFinal, string? NumeroAviso, DateOnly FechaInicial, int Incremento,
    bool Bloqueada, long Xmin) : IRequest<Result<LineaSerieResponse>>;

public sealed record DeleteLineaSerieCommand(Guid SerieId, Guid Id) : IRequest<Result>;
