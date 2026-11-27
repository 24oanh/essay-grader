import { useEffect, useRef, useState } from "react";
import { getAssignments } from "../api/assignmentApi";
import { extractFileText } from "../api/essayApi";

const ALLOWED_EXT = [".txt", ".pdf", ".docx"];

export default function EssayInput({ onSubmit, loading }) {
  const [text, setText] = useState("");
  const [assignments, setAssignments] = useState([]);
  const [assignmentId, setAssignmentId] = useState("");
  const [reading, setReading] = useState(false);
  const [fileName, setFileName] = useState("");
  const [fileError, setFileError] = useState("");
  const fileRef = useRef(null);

  const handleFile = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // cho phép chọn lại cùng một file
    if (!file) return;

    setFileError("");
    const lower = file.name.toLowerCase();
    if (!ALLOWED_EXT.some((ext) => lower.endsWith(ext))) {
      setFileName("");
      setFileError("Chỉ hỗ trợ file .docx, .pdf, .txt");
      return;
    }

    setReading(true);
    try {
      const { text: extracted } = await extractFileText(file);
      setText(extracted);
      setFileName(file.name);
    } catch (err) {
      setFileName("");
      setFileError(err.message);
    } finally {
      setReading(false);
    }
  };

  useEffect(() => {
    getAssignments().then(setAssignments).catch(() => { });
  }, []);

  const selected = assignments.find((a) => String(a.id) === assignmentId);

  const wordCount = text.trim() ? text.trim().split(/\s+/).length : 0;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!text.trim() || loading) return;
    onSubmit(text, assignmentId ? Number(assignmentId) : null);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label htmlFor="assignment" className="mb-1 block font-semibold text-gray-700">
          Đề bài (không bắt buộc)
        </label>
        <select
          id="assignment"
          value={assignmentId}
          onChange={(e) => setAssignmentId(e.target.value)}
          className="w-full rounded-lg border border-gray-300 p-2"
        >
          <option value="">Không chọn đề, nộp tự do</option>
          {assignments.map((a) => (
            <option key={a.id} value={a.id}>
              {a.title} (GV: {a.owner})
            </option>
          ))}
        </select>
        {selected?.description && (
          <div className="mt-2 rounded-lg border bg-gray-50 p-3">
            <p className="whitespace-pre-wrap text-sm text-gray-700">{selected.description}</p>
          </div>
        )}
      </div>
      <label htmlFor="essay" className="block font-semibold text-gray-700">
        Dán hoặc nhập bài luận
      </label>

      <textarea
        id="essay"
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={12}
        placeholder="Dán bài luận của bạn vào đây..."
        className="w-full rounded-lg border border-gray-300 p-3 focus:outline-none focus:ring-2 focus:ring-blue-500"
      />

      <div className="flex flex-wrap items-center gap-3">
        <input
          ref={fileRef}
          type="file"
          accept=".txt,.pdf,.docx"
          onChange={handleFile}
          className="hidden"
        />
        <button
          type="button"
          onClick={() => fileRef.current?.click()}
          disabled={reading || loading}
          className="rounded-lg border border-blue-600 px-4 py-2 text-blue-600 disabled:opacity-50"
        >
          {reading ? "Đang đọc file..." : "📎 Thêm file (.docx, .pdf, .txt)"}
        </button>
        {fileName && !fileError && <span className="text-sm text-gray-600">Đã nạp: {fileName}</span>}
        {fileError && <span className="text-sm text-red-600">{fileError}</span>}
      </div>

      <div className="flex items-center justify-between">
        <span className="text-sm text-gray-500">{wordCount} từ</span>

        <div className="space-x-2">
          <button
            type="button"
            onClick={() => setText("")}
            disabled={!text || loading}
            className="rounded-lg border px-4 py-2 text-gray-600 disabled:opacity-50"
          >
            Xóa
          </button>
          <button
            type="submit"
            disabled={!text.trim() || loading}
            className="rounded-lg bg-blue-600 px-4 py-2 text-white disabled:opacity-50"
          >
            {loading ? "Đang chấm..." : "Chấm điểm"}
          </button>
        </div>
      </div>
    </form>
  );
}