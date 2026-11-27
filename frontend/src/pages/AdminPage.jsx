import { useEffect, useState } from "react";
import { getUsers, changeRole, deleteUser, getActiveModel, setActiveModel } from "../api/authApi";
import { useAuth } from "../context/AuthContext";

const MODEL_OPTIONS = ["roberta-base", "deberta-v3-large"];

export default function AdminPage() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState([]);
  const [error, setError] = useState("");
  const [model, setModel] = useState({ active: "", available: [] });
  const [savingModel, setSavingModel] = useState(false);

  useEffect(() => {
    getUsers().then(setUsers).catch((e) => setError(e.message));
    getActiveModel().then(setModel).catch((e) => setError(e.message));
  }, []);

  const handleModelChange = async (name) => {
    setError("");
    setSavingModel(true);
    try {
      setModel(await setActiveModel(name));
    } catch (e) {
      setError(e.message);
    } finally {
      setSavingModel(false);
    }
  };

  const handleChange = async (id, role) => {
    setError("");
    try {
      const updated = await changeRole(id, role);
      setUsers((list) => list.map((u) => (u.id === id ? updated : u)));
    } catch (e) {
      setError(e.message);
    }
  };

  const handleDelete = async (u) => {
    if (
      !window.confirm(
        `Xóa tài khoản "${u.username}"? Toàn bộ bài luận, khiếu nại và đề bài của tài khoản này cũng sẽ bị xóa. Không thể hoàn tác.`
      )
    )
      return;
    setError("");
    try {
      await deleteUser(u.id);
      setUsers((list) => list.filter((x) => x.id !== u.id));
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3 rounded-lg border bg-white p-4 shadow-sm">
        <label htmlFor="scoring-model" className="font-medium">
          Mô hình chấm điểm:
        </label>
        <select
          id="scoring-model"
          value={model.active}
          disabled={savingModel}
          onChange={(e) => handleModelChange(e.target.value)}
          className="rounded border px-2 py-1 disabled:opacity-50"
        >
          {(model.available.length ? model.available : MODEL_OPTIONS).map((m) => (
            <option key={m} value={m}>
              {m}
            </option>
          ))}
        </select>
        {savingModel && <span className="text-sm text-gray-500">Đang lưu...</span>}
        <span className="text-sm text-gray-500">
          Áp dụng cho các lần chấm tiếp theo (deberta-v3-large nạp lần đầu có thể chậm).
        </span>
      </div>

      <h2 className="text-xl font-bold">Quản lý người dùng ({users.length})</h2>
      {error && <p className="text-red-600">{error}</p>}

      <div className="overflow-x-auto rounded-lg border bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="bg-gray-50 text-gray-500">
            <tr>
              <th className="p-3">Tên đăng nhập</th>
              <th className="p-3">Ngày tạo</th>
              <th className="p-3">Vai trò</th>
              <th className="p-3"></th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-t">
                <td className="p-3 font-medium">{u.username}</td>
                <td className="p-3 text-gray-500">
                  {new Date(u.createdAt).toLocaleDateString("vi-VN")}
                </td>
                <td className="p-3">
                  <select
                    value={u.role}
                    disabled={u.username === me.username}
                    onChange={(e) => handleChange(u.id, e.target.value)}
                    className="rounded border px-2 py-1 disabled:opacity-50"
                  >
                    <option value="USER">USER</option>
                    <option value="TEACHER">TEACHER</option> {/* [MỚI] */}
                    <option value="ADMIN">ADMIN</option>
                  </select>
                </td>
                <td className="p-3">
                  <button
                    onClick={() => handleDelete(u)}
                    disabled={u.username === me.username}
                    className="rounded bg-red-600 px-3 py-1 text-white hover:bg-red-700 disabled:opacity-50"
                  >
                    Xóa
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}