"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import type { Overview } from "@/types";

const get = <T,>(path: string) => () => api<T>(path);

export const useOverview = () =>
  useQuery({ queryKey: ["overview"], queryFn: get<Overview>("/api/admin/overview") });

export const useConversations = () =>
  useQuery({ queryKey: ["conversations"], queryFn: get<any[]>("/api/conversations") });

export const useConversation = (id: string) =>
  useQuery({ queryKey: ["conversation", id], queryFn: get<any>(`/api/conversations/${id}`) });

export const useDecisions = () =>
  useQuery({ queryKey: ["decisions"], queryFn: get<any[]>("/api/admin/decisions") });

export const useEscalations = () =>
  useQuery({ queryKey: ["escalations"], queryFn: get<any[]>("/api/admin/escalations") });

export const useReviewQueue = () =>
  useQuery({ queryKey: ["review-queue"], queryFn: get<any[]>("/api/admin/review-queue") });

export const useFraudOverview = () =>
  useQuery({ queryKey: ["fraud"], queryFn: get<any>("/api/admin/fraud-overview") });

export const useSecurity = () =>
  useQuery({ queryKey: ["security"], queryFn: get<any>("/api/admin/security") });

export const useAudit = () =>
  useQuery({ queryKey: ["audit"], queryFn: get<any[]>("/api/admin/audit") });

export const useErrors = () =>
  useQuery({ queryKey: ["errors"], queryFn: get<any[]>("/api/admin/errors") });
